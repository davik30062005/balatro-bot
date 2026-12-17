-- BalatroBot: mo mot TCP server tren 127.0.0.1 de chuong trinh ngoai (Python)
-- doc trang thai game va gui lenh. Giao thuc: moi lenh la mot dong van ban,
-- moi cau tra loi la mot dong JSON.

local Bot = { PORT = 12346 }

local socket = require("socket")
local server, client
local pending = ''   -- phan dong lenh chua nhan du
local stable = 0          -- so frame lien tiep game dang "san sang nhan lenh"
local NEED_STABLE = 10

---------------------------------------------------------------- JSON
local ARR = {}
local function arr(t) return setmetatable(t or {}, ARR) end

local function esc(s)
    return (s:gsub('[%c"\\]', function(c)
        if c == '"' then return '\\"' elseif c == '\\' then return '\\\\'
        elseif c == '\n' then return '\\n' end
        return string.format('\\u%04x', c:byte())
    end))
end

local function enc(v)
    local t = type(v)
    if t == 'boolean' then return tostring(v)
    elseif t == 'number' then
        if v ~= v or v == math.huge or v == -math.huge then return 'null' end
        return string.format('%.14g', v)
    elseif t == 'string' then return '"' .. esc(v) .. '"'
    elseif t == 'table' then
        local out = {}
        if getmetatable(v) == ARR then
            for i = 1, #v do out[i] = enc(v[i]) end
            return '[' .. table.concat(out, ',') .. ']'
        end
        for k, x in pairs(v) do
            if x ~= nil then out[#out + 1] = '"' .. esc(tostring(k)) .. '":' .. enc(x) end
        end
        return '{' .. table.concat(out, ',') .. '}'
    end
    return 'null'
end

---------------------------------------------------------------- doc trang thai
local STATE_NAMES
local function state_name()
    if not STATE_NAMES then
        STATE_NAMES = {}
        for k, v in pairs(G.STATES) do STATE_NAMES[v] = k end
    end
    if G.STATE ~= G.STATES.GAME_OVER and G.OVERLAY_MENU then
        if G.GAME and G.GAME.won and G.STAGE == G.STAGES.RUN and G.SETTINGS.paused then return 'WIN' end
        return 'OVERLAY'
    end
    return STATE_NAMES[G.STATE] or 'UNKNOWN'
end

local function card_info(c)
    local t = {}
    local ab = c.ability or {}
    t.name = ab.name
    t.set = ab.set
    t.key = c.config and c.config.center and c.config.center.key
    t.cost = c.cost
    t.sell = c.sell_cost
    t.debuff = c.debuff and true or false
    t.face_down = c.facing == 'back'
    t.seal = c.seal
    t.eternal = ab.eternal and true or false
    if c.edition then
        t.edition = c.edition.type or (c.edition.negative and 'negative') or (c.edition.polychrome and 'polychrome')
            or (c.edition.holo and 'holo') or (c.edition.foil and 'foil')
    end
    if c.base and c.base.suit then
        t.suit = c.base.suit      -- Spades / Hearts / Clubs / Diamonds
        t.rank = c.base.id        -- 2..14 (14 = Ace)
        t.nominal = c.base.nominal
    end
    if ab.set == 'Joker' then
        -- so lieu tho cua joker de ben Python uoc luong diem
        t.mult = ab.mult; t.x_mult = ab.x_mult; t.t_mult = ab.t_mult; t.t_chips = ab.t_chips
        t.type = ab.type
        if type(ab.extra) == 'number' then t.extra = ab.extra
        elseif type(ab.extra) == 'table' then
            t.extra = {}
            for k, v in pairs(ab.extra) do
                if type(v) == 'number' or type(v) == 'string' then t.extra[k] = v end
            end
        end
    end
    if ab.consumeable then
        t.hand_type = ab.consumeable.hand_type
        local ok, usable = pcall(c.can_use_consumeable, c, true, true)
        t.usable = ok and usable and true or false
    end
    return t
end

local function cards_of(area)
    local out = arr()
    if area and area.cards then
        for i = 1, #area.cards do out[i] = card_info(area.cards[i]) end
    end
    return out
end

local PACK_STATES
local function in_pack()
    PACK_STATES = PACK_STATES or {
        [G.STATES.TAROT_PACK] = true, [G.STATES.PLANET_PACK] = true, [G.STATES.SPECTRAL_PACK] = true,
        [G.STATES.STANDARD_PACK] = true, [G.STATES.BUFFOON_PACK] = true,
    }
    return PACK_STATES[G.STATE]
end

-- Nut Cash Out nam trong mot UIBox rieng (khong phai con cua G.round_eval)
local function find_cash_out()
    if not (G.I and G.I.UIBOX) then return nil end
    for _, box in pairs(G.I.UIBOX) do
        if box.UIRoot and box.get_UIE_by_ID then
            local b = box:get_UIE_by_ID('cash_out_button')
            if b and b.config and b.config.button == 'cash_out' then return b end
        end
    end
end

-- Game co dang dung yen cho nguoi choi bam nut khong?
local function is_ready()
    if not G or not G.STATE or not G.STATES then return false end
    local S, s = G.STATES, G.STATE
    if s == S.GAME_OVER then return G.STATE_COMPLETE and G.OVERLAY_MENU ~= nil end
    if G.OVERLAY_MENU then return G.GAME and G.GAME.won and G.SETTINGS.paused and G.STAGE == G.STAGES.RUN end
    if G.CONTROLLER.locked then return false end
    if s == S.MENU then return G.MAIN_MENU_UI ~= nil end
    if not G.GAME or (G.GAME.STOP_USE or 0) > 0 then return false end
    if G.play and G.play.cards and G.play.cards[1] then return false end
    if s == S.SELECTING_HAND then
        return G.STATE_COMPLETE and G.hand and #G.hand.cards > 0
    elseif s == S.BLIND_SELECT then
        return G.STATE_COMPLETE and G.blind_select and G.blind_select_opts and true
    elseif s == S.SHOP then
        return G.STATE_COMPLETE and G.shop and G.shop_jokers and true
    elseif s == S.ROUND_EVAL then
        return G.round_eval and find_cash_out() and true
    elseif in_pack() then
        if not (G.STATE_COMPLETE and G.pack_cards and G.pack_cards.cards[1]) then return false end
        if s == S.TAROT_PACK or s == S.SPECTRAL_PACK then
            return G.hand and (G.hand.cards[1] or G.hand.config.card_limit <= 0) and true
        end
        return true
    end
    return false
end

local function get_state()
    local s = { state = state_name(), ready = stable >= NEED_STABLE }
    if not G.GAME or G.STAGE ~= G.STAGES.RUN then return s end
    local g = G.GAME
    s.dollars = g.dollars
    s.bankrupt_at = g.bankrupt_at
    s.ante = g.round_resets.ante
    s.round = g.round
    s.chips = g.chips
    s.won = g.won and true or false
    s.hands_left = g.current_round.hands_left
    s.discards_left = g.current_round.discards_left
    s.blind_on_deck = g.blind_on_deck
    if g.blind then
        s.blind = { name = g.blind.name, chips = g.blind.chips, boss = g.blind.boss and true or false,
                    disabled = g.blind.disabled and true or false }
        -- The Eye: cac loai tay da danh trong vong; The Mouth: loai tay duy nhat duoc danh
        local used = arr()
        if type(g.blind.hands) == 'table' then
            for name, v in pairs(g.blind.hands) do if v then used[#used + 1] = name end end
        end
        s.blind.hands_used = used
        if type(g.blind.only_hand) == 'string' then s.blind.only_hand = g.blind.only_hand end
    end
    s.hand_levels = {}
    for name, h in pairs(g.hands) do
        s.hand_levels[name] = { chips = h.chips, mult = h.mult, level = h.level, played = h.played }
    end
    s.hand = cards_of(G.hand)
    s.jokers = cards_of(G.jokers)
    s.consumables = cards_of(G.consumeables)
    s.deck = cards_of(G.deck)
    s.joker_limit = G.jokers and G.jokers.config.card_limit
    s.hand_size = G.hand and G.hand.config.card_limit
    s.consumable_limit = G.consumeables and G.consumeables.config.card_limit
    if G.STATE == G.STATES.SHOP and G.shop_jokers then
        s.shop = { cards = cards_of(G.shop_jokers), vouchers = cards_of(G.shop_vouchers),
                   boosters = cards_of(G.shop_booster), reroll_cost = g.current_round.reroll_cost }
    end
    if in_pack() and G.pack_cards then
        s.pack = { cards = cards_of(G.pack_cards), choices = g.pack_choices }
    end
    return s
end

---------------------------------------------------------------- lenh
local function fake(card) return { config = { ref_table = card } } end
local function afford(cost) return cost <= 0 or cost <= G.GAME.dollars - G.GAME.bankrupt_at end

local function highlight(idx)
    if not (G.hand and G.hand.cards) then return #idx == 0 end
    G.hand:unhighlight_all()
    for _, i in ipairs(idx) do
        local c = G.hand.cards[i]
        if not c then G.hand:unhighlight_all(); return false end
        G.hand:add_to_highlighted(c, true)
    end
    return true
end

local function has_room(card)
    local set = card.ability.set
    local neg = (card.edition and card.edition.negative) and 1 or 0
    if set == 'Joker' then return #G.jokers.cards < G.jokers.config.card_limit + neg end
    if card.ability.consumeable then return #G.consumeables.cards < G.consumeables.config.card_limit + neg end
    return true
end

local CMD = {}

function CMD.play(idx)
    if G.STATE ~= G.STATES.SELECTING_HAND then return 'wrong state' end
    if #idx < 1 or #idx > 5 then return 'need 1-5 cards' end
    if not highlight(idx) then return 'bad card index' end
    G.FUNCS.play_cards_from_highlighted(nil)
end

function CMD.discard(idx)
    if G.STATE ~= G.STATES.SELECTING_HAND then return 'wrong state' end
    if G.GAME.current_round.discards_left <= 0 then return 'no discards left' end
    if #idx < 1 or #idx > 5 then return 'need 1-5 cards' end
    if not highlight(idx) then return 'bad card index' end
    G.FUNCS.discard_cards_from_highlighted(nil)
end

function CMD.select_blind()
    if G.STATE ~= G.STATES.BLIND_SELECT then return 'wrong state' end
    local opt = G.blind_select_opts[string.lower(G.GAME.blind_on_deck or 'Small')]
    local btn = opt and opt:get_UIE_by_ID('select_blind_button')
    if not btn then return 'no blind button' end
    G.FUNCS.select_blind(btn)
end

function CMD.cash_out()
    if G.STATE ~= G.STATES.ROUND_EVAL or not G.round_eval then return 'wrong state' end
    local btn = find_cash_out()
    if not btn then return 'no cash out button' end
    G.FUNCS.cash_out(btn)
end

function CMD.buy(idx)
    if G.STATE ~= G.STATES.SHOP then return 'wrong state' end
    local c = G.shop_jokers.cards[idx[1] or 0]
    if not c then return 'bad index' end
    if not afford(c.cost) then return 'cannot afford' end
    if not has_room(c) then return 'no room' end
    G.FUNCS.buy_from_shop(fake(c))
end

local function buy_usable(area)
    return function(idx)
        if G.STATE ~= G.STATES.SHOP then return 'wrong state' end
        local c = area().cards[idx[1] or 0]
        if not c then return 'bad index' end
        if not afford(c.cost) then return 'cannot afford' end
        G.FUNCS.use_card(fake(c))
    end
end
CMD.buy_voucher = buy_usable(function() return G.shop_vouchers end)
CMD.buy_booster = buy_usable(function() return G.shop_booster end)

function CMD.reroll()
    if G.STATE ~= G.STATES.SHOP then return 'wrong state' end
    if not afford(G.GAME.current_round.reroll_cost) then return 'cannot afford' end
    G.FUNCS.reroll_shop({ config = {} })
end

function CMD.next_round()
    if G.STATE ~= G.STATES.SHOP or not G.shop then return 'wrong state' end
    G.FUNCS.toggle_shop({ config = {} })
end

-- pack <vi tri la trong goi> [vi tri cac la tren tay can chon truoc]
function CMD.pack(idx)
    if not in_pack() or not G.pack_cards then return 'wrong state' end
    local c = G.pack_cards.cards[idx[1] or 0]
    if not c then return 'bad index' end
    local targets = {}
    for i = 2, #idx do targets[#targets + 1] = idx[i] end
    if not highlight(targets) then return 'bad hand index' end
    if c.ability.consumeable then
        if not c:can_use_consumeable() then return 'cannot use' end
    elseif not has_room(c) then return 'no room' end
    G.FUNCS.use_card(fake(c))
end

function CMD.skip_pack()
    if not in_pack() then return 'wrong state' end
    G.FUNCS.skip_booster({ config = {} })
end

-- use <vi tri la tieu hao> [vi tri cac la tren tay]
function CMD.use(idx)
    local c = G.consumeables and G.consumeables.cards[idx[1] or 0]
    if not c then return 'bad index' end
    local targets = {}
    for i = 2, #idx do targets[#targets + 1] = idx[i] end
    if not highlight(targets) then return 'bad hand index' end
    if not c:can_use_consumeable() then return 'cannot use' end
    G.FUNCS.use_card(fake(c))
end

function CMD.sell_joker(idx)
    local c = G.jokers and G.jokers.cards[idx[1] or 0]
    if not c then return 'bad index' end
    if not c:can_sell_card() then return 'cannot sell' end
    G.FUNCS.sell_card(fake(c))
end

function CMD.start()
    if G.OVERLAY_MENU then G.FUNCS.exit_overlay_menu() end
    G.FUNCS.start_run(nil, { stake = 1 })
end

function CMD.continue()
    if not G.OVERLAY_MENU then return 'no overlay' end
    G.FUNCS.exit_overlay_menu()
end

function CMD.speed(idx)
    G.SETTINGS.GAMESPEED = math.max(0.5, math.min(idx[1] or 4, 64))
end

local NO_READY_NEEDED = { speed = true }

local function handle(line)
    local words = {}
    for w in line:gmatch('%S+') do words[#words + 1] = w end
    local name = words[1]
    if not name then return { ok = false, error = 'empty' } end
    if name == 'state' then return get_state() end
    local fn = CMD[name]
    if not fn then return { ok = false, error = 'unknown command' } end
    if stable < NEED_STABLE and not NO_READY_NEEDED[name] then return { ok = false, error = 'not ready' } end
    local idx = {}
    for i = 2, #words do idx[#idx + 1] = tonumber(words[i]) end
    local ok, err = pcall(fn, idx)
    if not ok then return { ok = false, error = 'lua: ' .. tostring(err) } end
    if err then return { ok = false, error = err } end
    if not NO_READY_NEEDED[name] then stable = 0 end
    return { ok = true }
end

---------------------------------------------------------------- vong lap
function Bot.update(dt)
    if not G or not G.STATES then return end
    if not server then
        server = assert(socket.bind('127.0.0.1', Bot.PORT))
        server:settimeout(0)
        print('[BalatroBot] listening on 127.0.0.1:' .. Bot.PORT)
    end

    local ok, r = pcall(is_ready)
    if ok and r then stable = stable + 1 else stable = 0 end

    local incoming = server:accept()
    if incoming then
        if client then client:close() end
        client = incoming
        client:settimeout(0)
        client:setoption('tcp-nodelay', true)
    end
    if not client then return end

    for _ = 1, 8 do
        local line, err, part = client:receive('*l')
        if not line then
            if part and part ~= '' then pending = pending .. part end
            if err == 'closed' then client:close(); client = nil; pending = '' end
            return
        end
        line = pending .. line
        pending = ''
        local okh, res = pcall(handle, line)
        if not okh then res = { ok = false, error = 'lua: ' .. tostring(res) } end
        client:settimeout(1)
        client:send(enc(res) .. '\n')
        client:settimeout(0)
    end
end

return Bot
