"""Chiến thuật theo luật cố định. Mỗi hàm nhận trạng thái game và trả về
danh sách lệnh ứng viên theo thứ tự ưu tiên (lệnh đầu tiên được game chấp nhận sẽ được dùng).

Chỉ số lá bài gửi cho game là 1-based.
"""
import math
import random
from collections import Counter

from scoring import all_plays, best_play, is_stone, make_ctx, rank_counts, score_combo

# ---------------------------------------------------------------- bảng ưu tiên joker (0-10)
JOKER_SCORE = {
    # nhân mult mạnh
    "j_blueprint": 10, "j_brainstorm": 10, "j_triboulet": 10, "j_cavendish": 10,
    "j_family": 8, "j_trio": 9, "j_duo": 9, "j_order": 8, "j_tribe": 9,
    "j_baron": 7, "j_photograph": 8, "j_bloodstone": 8, "j_blackboard": 7,
    "j_hologram": 7, "j_constellation": 8, "j_lucky_cat": 6, "j_glass": 6,
    "j_ramen": 7, "j_campfire": 7, "j_madness": 6, "j_vampire": 6, "j_obelisk": 5,
    "j_steel_joker": 6, "j_card_sharp": 6, "j_acrobat": 7, "j_stencil": 5,
    "j_ancient": 7, "j_idol": 6, "j_seeing_double": 6, "j_flower_pot": 5,
    "j_baseball": 5, "j_throwback": 5, "j_drivers_license": 5, "j_hit_the_road": 5,
    "j_caino": 9, "j_yorick": 8, "j_chicot": 7, "j_perkeo": 7,
    # cộng mult
    "j_joker": 6, "j_jolly": 7, "j_zany": 6, "j_mad": 6, "j_crazy": 6, "j_droll": 7,
    "j_half": 7, "j_gros_michel": 8, "j_misprint": 7, "j_abstract": 7,
    "j_mystic_summit": 6, "j_fibonacci": 7, "j_even_steven": 6, "j_smiley": 7,
    "j_scholar": 6, "j_walkie_talkie": 6, "j_supernova": 7, "j_green_joker": 7,
    "j_ride_the_bus": 6, "j_red_card": 5, "j_popcorn": 7, "j_swashbuckler": 6,
    "j_trousers": 7, "j_flash": 6, "j_ceremonial": 5, "j_fortune_teller": 6,
    "j_onyx_agate": 7, "j_shoot_the_moon": 6, "j_bootstraps": 6, "j_erosion": 4,
    "j_greedy_joker": 6, "j_lusty_joker": 6, "j_wrathful_joker": 6, "j_gluttenous_joker": 6,
    "j_raised_fist": 5,
    # cộng chip
    "j_sly": 5, "j_wily": 5, "j_clever": 5, "j_devious": 5, "j_crafty": 5,
    "j_banner": 6, "j_scary_face": 5, "j_odd_todd": 5, "j_blue_joker": 6,
    "j_stuntman": 6, "j_bull": 6, "j_arrowhead": 6, "j_ice_cream": 6, "j_runner": 5,
    "j_square": 5, "j_castle": 5, "j_wee": 6, "j_stone": 4,
    # tiện ích / kinh tế
    "j_hanging_chad": 6, "j_sock_and_buskin": 6, "j_hack": 5, "j_dusk": 6, "j_mime": 5,
    "j_four_fingers": 5, "j_shortcut": 5, "j_splash": 4, "j_smeared": 5, "j_pareidolia": 4,
    "j_golden": 6, "j_to_the_moon": 6, "j_rocket": 6, "j_cloud_9": 5, "j_egg": 3,
    "j_delayed_grat": 4, "j_business": 4, "j_faceless": 4, "j_mail": 4, "j_gift": 4,
    "j_juggler": 5, "j_drunkard": 5, "j_troubadour": 5, "j_turtle_bean": 5,
    "j_space": 6, "j_burglar": 5, "j_dna": 6, "j_oops": 4,
    "j_credit_card": 2, "j_chaos": 3, "j_8_ball": 3, "j_superposition": 3,
    "j_seance": 2, "j_riff_raff": 4, "j_marble": 3, "j_loyalty_card": 5,
    "j_luchador": 3, "j_diet_cola": 3, "j_mr_bones": 4, "j_matador": 2,
    "j_merry_andy": 5, "j_certificate": 4, "j_hallucination": 3, "j_vagabond": 4,
    "j_midas_mask": 4, "j_ring_master": 2, "j_invisible": 5, "j_satellite": 4,
    "j_cartomancer": 4, "j_astronomer": 4, "j_burnt": 5, "j_trading": 4,
    "j_reserved_parking": 3, "j_ticket": 3, "j_selzer": 5, "j_rough_gem": 5,
    "j_todo_list": 4, "j_sixth_sense": 2, "j_troubadour": 5,
}
DEFAULT_JOKER_SCORE = 4

# Tarot dùng được ngay, không cần chọn lá
SAFE_TAROTS = {"c_hermit", "c_temperance", "c_high_priestess", "c_emperor",
               "c_wheel_of_fortune", "c_judgement"}
# Tarot cường hoá lá bài: số lá cần chọn
ENHANCE_TAROTS = {"c_magician": 2, "c_empress": 2, "c_heirophant": 2,
                  "c_lovers": 1, "c_chariot": 1, "c_justice": 1, "c_devil": 1}


# Tay bài yêu thích "chứa" những loại nào (để khớp joker có điều kiện như Jolly, Droll, The Tribe)
CONTAINS = {
    "Pair": {"Pair"}, "Two Pair": {"Pair", "Two Pair"},
    "Three of a Kind": {"Pair", "Three of a Kind"},
    "Straight": {"Straight"}, "Flush": {"Flush"},
    "Full House": {"Pair", "Two Pair", "Three of a Kind", "Full House"},
    "Four of a Kind": {"Pair", "Three of a Kind", "Four of a Kind"},
    "Straight Flush": {"Straight", "Flush", "Straight Flush"},
}


def joker_score(card, fav=None):
    """Điểm ưu tiên của joker. `fav`: tay bài bot đang theo (None nếu chưa rõ)."""
    s = JOKER_SCORE.get(card.get("key"), DEFAULT_JOKER_SCORE)
    typ = card.get("type")
    if fav and typ:
        s += 2 if typ in CONTAINS.get(fav, {fav}) else -3
    ed = card.get("edition")
    if ed == "polychrome":
        s += 3
    elif ed in ("holo", "foil"):
        s += 1
    elif ed == "negative":
        s += 4
    return s


def favourite_hand(state):
    """Loại tay bài bot đánh nhiều nhất (để nâng cấp bằng hành tinh)."""
    levels = state.get("hand_levels") or {}
    best, best_key = "Pair", (-1, -1)
    for name, h in levels.items():
        if name == "High Card":
            continue
        key = (h.get("played", 0), h.get("level", 1))
        if key > best_key:
            best, best_key = name, key
    return best


def committed_hand(state):
    """Tay bài yêu thích, chỉ khi đã đánh đủ nhiều để tin được; ngược lại None."""
    fav = favourite_hand(state)
    played = ((state.get("hand_levels") or {}).get(fav) or {}).get("played", 0)
    return fav if played >= 5 else None


# ---------------------------------------------------------------- đánh / bỏ bài
def _keep_candidates(hand, best_idx):
    """Các phương án 'giữ lại' đáng thử khi bỏ bài."""
    n = len(hand)
    cands = [set(best_idx)]
    # giữ đồng chất
    for suit in ("Spades", "Hearts", "Clubs", "Diamonds"):
        idx = {i for i, c in enumerate(hand)
               if not is_stone(c) and (c["suit"] == suit or c.get("key") == "m_wild")}
        if len(idx) >= 3:
            cands.append(idx)
    # giữ các bộ đôi / ba
    rc = rank_counts(hand)
    groups = {i for i, c in enumerate(hand) if not is_stone(c) and rc[c["rank"]] >= 2}
    if groups:
        cands.append(groups)
        # đôi + các lá to (A, K)
        cands.append(groups | {i for i, c in enumerate(hand) if not is_stone(c) and c["rank"] >= 13})
    # giữ hướng sảnh: cửa sổ 5 rank chứa nhiều rank khác nhau nhất
    first = {}
    for i, c in enumerate(hand):
        if not is_stone(c):
            first.setdefault(c["rank"], i)
            if c["rank"] == 14:
                first.setdefault(1, i)
    best_win = set()
    for lo in range(1, 11):
        win = {first[r] for r in range(lo, lo + 5) if r in first}
        if len(win) > len(best_win):
            best_win = win
    if len(best_win) >= 3:
        cands.append(best_win)
    # giữ lá đặc biệt (thép, kính...) thì bỏ qua cho đơn giản
    uniq = []
    for k in cands:
        if k not in uniq and len(k) < n:
            uniq.append(k)
    return uniq


def _discard_for(hand, keep):
    """Chọn tối đa 5 lá ngoài `keep` để bỏ, ưu tiên bỏ lá nhỏ."""
    rest = [i for i in range(len(hand)) if i not in keep]
    rest.sort(key=lambda i: (hand[i].get("key") not in (None, "c_base"),   # giữ lá cường hoá
                             0 if is_stone(hand[i]) else hand[i]["rank"]))
    return rest[:5]


def _blind_filter(blind):
    """Boss giới hạn loại tay bài: trả về hàm kiểm tra tên tay bài, hoặc None."""
    if blind.get("disabled"):
        return None
    if blind.get("name") == "The Eye":          # không được lặp lại loại tay bài
        used = set(blind.get("hands_used") or [])
        return (lambda n: n not in used) if used else None
    if blind.get("name") == "The Mouth":        # chỉ được đánh một loại tay bài
        only = blind.get("only_hand")
        return (lambda n: n == only) if only else None
    return None


def _add_fillers(hand, idx, score, name, ctx, allowed):
    """Đánh kèm lá rác (không ghi điểm) để rút thêm bài mới mà không tốn lượt bỏ."""
    idx = list(idx)
    rest = [i for i in range(len(hand)) if i not in idx]
    rc = rank_counts([hand[i] for i in rest])
    suit_n = Counter(hand[i]["suit"] for i in rest if not is_stone(hand[i]))

    def junk(i):
        c = hand[i]
        if is_stone(c) or c.get("key") not in (None, "c_base") or c.get("edition") or c.get("seal"):
            return False
        return rc[c["rank"]] < 2 and suit_n[c["suit"]] < 3

    for i in sorted((i for i in rest if junk(i)), key=lambda i: hand[i]["rank"]):
        if len(idx) >= 5:
            break
        trial = sorted(idx + [i])
        sc, nm = score_combo(hand, trial, ctx)
        if sc >= score - 1e-6 and (allowed is None or allowed(nm)):
            idx, score, name = trial, sc, nm
    return idx, score, name


def hand_action(state, samples=30, rng=random):
    """Quyết định đánh hay bỏ. Trả về (danh sách lệnh ứng viên, mô tả)."""
    hand = state["hand"]
    ctx = make_ctx(state)
    blind = state.get("blind") or {}
    psychic = blind.get("name") == "The Psychic" and not blind.get("disabled")
    sizes = (5,) if psychic and len(hand) >= 5 else (1, 2, 3, 4, 5)
    allowed = _blind_filter(blind)

    score, idx, name = best_play(hand, ctx, sizes, allowed)
    if not idx:                                   # boss cấm hết: đành đánh tay tốt nhất
        allowed = None
        score, idx, name = best_play(hand, ctx, sizes)
    need = max(0, (blind.get("chips") or 0) - (state.get("chips") or 0))
    hands_left = max(1, state.get("hands_left", 1))
    discards_left = state.get("discards_left", 0)

    def play(i, sc, nm):
        if sc < need and hands_left > 1:
            i, sc, nm = _add_fillers(hand, i, sc, nm, ctx, allowed)
        cmd = "play " + " ".join(str(x + 1) for x in i)
        return cmd, f"{nm} ~{sc:,.0f} (cần {need:,.0f})"

    play_cmd, info = play(idx, score, name)
    if score >= need or discards_left <= 0:
        return [play_cmd], "Đánh " + info
    # đang đúng tiến độ: đánh luôn, để dành lượt bỏ cho tay xấu về sau
    if hands_left > 1 and score >= 1.25 * need / hands_left:
        return [play_cmd], "Đánh " + info

    deck = state.get("deck") or []
    capped_now = min(score, need)
    best_ev, best_discard = capped_now, None
    # sau khi bỏ, joker kiểu Banner/Mystic Summit thay đổi theo số lượt bỏ còn lại
    ctx_after = dict(ctx, discards_left=ctx["discards_left"] - 1)
    for keep in _keep_candidates(hand, idx):
        discard = _discard_for(hand, keep)
        if not discard:
            continue
        dset = set(discard)
        remain = [c for i, c in enumerate(hand) if i not in dset]
        k = min(len(discard), len(deck))
        if k == 0:
            continue
        total = 0.0
        for _ in range(samples):
            new_hand = remain + rng.sample(deck, k)
            sc, _, _ = best_play(new_hand, ctx_after, sizes, allowed)
            total += min(max(sc, 0), need)
        ev = total / samples
        if ev > best_ev:
            best_ev, best_discard = ev, discard

    if best_discard and best_ev <= capped_now * 1.1:
        best_discard = None          # lợi quá ít, đánh luôn
    if best_discard:
        cmd = "discard " + " ".join(str(i + 1) for i in sorted(best_discard))
        return [cmd, play_cmd], f"Bỏ {len(best_discard)} lá (kỳ vọng ~{best_ev:,.0f}, hiện {info})"
    return [play_cmd], "Đánh " + info


# ---------------------------------------------------------------- dùng lá tiêu hao
def consumable_actions(state):
    cmds = []
    for i, c in enumerate(state.get("consumables") or [], 1):
        if not c.get("usable"):
            continue
        if c.get("set") == "Planet" or c.get("key") in SAFE_TAROTS:
            cmds.append(f"use {i}")
    return cmds


# ---------------------------------------------------------------- chấm joker bằng mô phỏng
# Joker mà bộ tính điểm mô hình hoá đúng giá trị hiện tại -> tin kết quả mô phỏng.
# Joker khác (kinh tế, tích luỹ dần) dùng bảng JOKER_SCORE.
SIM_KEYS = {
    "j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker",
    "j_half", "j_banner", "j_mystic_summit", "j_abstract", "j_gros_michel", "j_cavendish",
    "j_misprint", "j_stuntman", "j_blue_joker", "j_bull", "j_blackboard", "j_flower_pot",
    "j_scary_face", "j_smiley", "j_arrowhead", "j_onyx_agate", "j_bloodstone", "j_photograph",
    "j_triboulet", "j_fibonacci", "j_even_steven", "j_odd_todd", "j_scholar", "j_walkie_talkie",
    "j_baron", "j_shoot_the_moon", "j_raised_fist", "j_stencil", "j_bootstraps", "j_steel_joker",
    "j_stone", "j_erosion", "j_popcorn", "j_ramen", "j_ice_cream", "j_hanging_chad",
    "j_sock_and_buskin", "j_hack", "j_mime", "j_seeing_double", "j_blueprint", "j_brainstorm",
    "j_splash", "j_four_fingers", "j_shortcut", "j_smeared", "j_pareidolia",
}
# Joker đổi cách nhận diện tay bài -> phải duyệt lại toàn bộ cách đánh
ENABLERS = {"j_splash", "j_four_fingers", "j_shortcut", "j_smeared", "j_pareidolia",
            "j_blueprint", "j_brainstorm"}


class BuildEval:
    """Ước lượng điểm trung bình mỗi tay bài của bộ bài hiện tại với một bộ joker cho trước."""

    def __init__(self, state, n=24, seed=0):
        rng = random.Random(seed)
        pool = (state.get("deck") or []) + (state.get("hand") or [])
        # rút dư 3 lá so với cỡ tay để mô phỏng việc được bỏ bài tìm tay mạnh
        size = min((state.get("hand_size") or 8) + 3, len(pool))
        self.state = dict(state, hand=[], deck=pool)
        self.hands = [rng.sample(pool, size) for _ in range(n)] if size else []
        self.owned = state.get("jokers") or []
        base_ctx = self._ctx(self.owned)
        self.cands = [self._candidates(h, base_ctx) for h in self.hands]
        self.base = self.mean(self.owned)

    def _ctx(self, jokers):
        return make_ctx(dict(self.state, jokers=jokers))

    @staticmethod
    def _candidates(hand, ctx):
        plays = sorted(all_plays(hand, ctx), key=lambda t: -t[0])
        keep, seen = [], set()
        for k, (_, combo, name) in enumerate(plays):
            if k < 6 or name not in seen:        # 6 cách tốt nhất + tốt nhất của mỗi loại tay
                keep.append(combo)
            seen.add(name)
        return keep

    def mean(self, jokers, full=False):
        if not self.hands:
            return 0.0
        ctx = self._ctx(jokers)
        total = 0.0
        for hand, cands in zip(self.hands, self.cands):
            if full:
                total += max(best_play(hand, ctx)[0], 0)
            else:
                total += max(score_combo(hand, c, ctx)[0] for c in cands)
        return total / len(self.hands)


_eval_cache = {}


def _get_eval(state):
    owned = state.get("jokers") or []
    sig = (state.get("round"), len(state.get("deck") or []), tuple(
        (j.get("key"), j.get("mult"), j.get("x_mult"), j.get("edition")) for j in owned))
    if _eval_cache.get("sig") != sig:
        _eval_cache["sig"] = sig
        _eval_cache["ev"] = BuildEval(state, seed=state.get("round") or 0)
    return _eval_cache["ev"]


def _combine(card, ratio):
    """Đổi tỉ lệ tăng điểm thành thang 0-12 (x1.1 -> ~5, x1.5 -> ~8.7, x2 -> 12)."""
    key = card.get("key")
    if key in SIM_KEYS or card.get("type") or ratio > 1.03:
        s = 4 + 8 * math.log2(max(ratio, 0.5))
    else:
        s = JOKER_SCORE.get(key, DEFAULT_JOKER_SCORE)
        if card.get("edition") in ("holo", "foil"):
            s += 1
        elif card.get("edition") == "polychrome":
            s += 3
    if card.get("edition") == "negative":
        s += 4
    return max(0.0, min(s, 12.0))


def rate_jokers(state, offers):
    """Trả về (điểm của từng joker đang có, điểm của từng joker được chào bán)."""
    ev = _get_eval(state)
    owned = ev.owned
    if ev.base <= 0:
        return [joker_score(j) for j in owned], [joker_score(c) for c in offers]
    owned_scores = []
    for k, j in enumerate(owned):
        without = owned[:k] + owned[k + 1:]
        m = ev.mean(without, full=j.get("key") in ENABLERS)
        owned_scores.append(_combine(j, ev.base / m if m > 0 else 2.0))
    offer_scores = []
    for c in offers:
        m = ev.mean(owned + [c], full=c.get("key") in ENABLERS)
        offer_scores.append(_combine(c, m / ev.base))
    return owned_scores, offer_scores


# ---------------------------------------------------------------- cửa hàng
def _reserve(state):
    """Số tiền nên giữ lại để ăn lãi ($1 mỗi $5, tối đa $25)."""
    ante = state.get("ante", 1)
    if ante <= 1:
        return 0
    if ante <= 3:
        return 10
    return 25


def shop_actions(state, rerolls_done=0):
    shop = state.get("shop") or {}
    money = state.get("dollars", 0)
    reserve = _reserve(state)
    jokers = state.get("jokers") or []
    room = len(jokers) < (state.get("joker_limit") or 5)
    cons_room = len(state.get("consumables") or []) < (state.get("consumable_limit") or 2)
    fav = favourite_hand(state)
    cmds = list(consumable_actions(state))

    def ok(cost, score=0):
        return cost <= money and (money - cost >= reserve or score >= 9)

    # 1. joker
    shop_jokers = [(i, c) for i, c in enumerate(shop.get("cards") or [], 1) if c.get("set") == "Joker"]
    owned_scores, offer_scores = rate_jokers(state, [c for _, c in shop_jokers])
    offers = [(sc, i, c) for sc, (i, c) in zip(offer_scores, shop_jokers)]
    offers.sort(key=lambda t: -t[0])
    min_buy = 5 if state.get("ante", 1) <= 2 else 5.5
    for sc, i, c in offers:
        if sc < min_buy or not ok(c.get("cost", 99), sc):
            continue
        if room or c.get("edition") == "negative":
            cmds.append(f"buy {i}")
        else:
            sellable = [(owned_scores[k - 1], k) for k, j in enumerate(jokers, 1)
                        if not j.get("eternal")]
            if sellable:
                worst, k = min(sellable)
                if sc >= worst + 1.5:
                    cmds.append(f"sell_joker {k}")

    # 2. hành tinh / tarot an toàn
    for i, c in enumerate(shop.get("cards") or [], 1):
        cost = c.get("cost", 99)
        if not cons_room or cost > money:
            continue
        if c.get("set") == "Planet":
            # hành tinh của tay bài đang theo: luôn mua, kể cả khi phải tiêu vào tiền dự trữ
            if c.get("hand_type") == fav or money - cost >= reserve + 15:
                cmds.append(f"buy {i}")
        elif c.get("key") in SAFE_TAROTS and c.get("usable") and money - cost >= reserve + 5:
            cmds.append(f"buy {i}")

    # 3. voucher
    for i, c in enumerate(shop.get("vouchers") or [], 1):
        if money - c.get("cost", 99) >= max(reserve, 10):
            cmds.append(f"buy_voucher {i}")

    # 4. gói bài
    for i, c in enumerate(shop.get("boosters") or [], 1):
        key, cost = c.get("key") or "", c.get("cost", 99)
        if not ok(cost):
            continue
        if "buffoon" in key and room:
            cmds.append(f"buy_booster {i}")
        elif "celestial" in key and money - cost >= reserve + 4:
            cmds.append(f"buy_booster {i}")
        elif "arcana" in key and money - cost >= reserve + 8:
            cmds.append(f"buy_booster {i}")

    # 5. đổi hàng
    rc = shop.get("reroll_cost", 5)
    if rerolls_done < 8 and money - rc >= reserve + 3:
        cmds.append("reroll")

    cmds.append("next_round")
    return cmds


# ---------------------------------------------------------------- mở gói bài
def pack_actions(state):
    pack = state.get("pack") or {}
    cards = pack.get("cards") or []
    st = state.get("state")
    cmds = []
    if st == "BUFFOON_PACK":
        room = len(state.get("jokers") or []) < (state.get("joker_limit") or 5)
        _, scores = rate_jokers(state, cards)
        order = sorted(((sc, i) for i, sc in enumerate(scores, 1)), reverse=True)
        for _, i in order:
            if room or cards[i - 1].get("edition") == "negative":
                cmds.append(f"pack {i}")
    elif st == "PLANET_PACK":
        fav = favourite_hand(state)
        levels = state.get("hand_levels") or {}
        order = sorted(
            range(1, len(cards) + 1),
            key=lambda i: (cards[i - 1].get("hand_type") != fav,
                           -(levels.get(cards[i - 1].get("hand_type") or "", {}).get("played", 0))),
        )
        cmds += [f"pack {i}" for i in order]
    elif st == "TAROT_PACK":
        hand = state.get("hand") or []
        plain = sorted((i for i, c in enumerate(hand, 1) if c.get("key") == "c_base"),
                       key=lambda i: -hand[i - 1]["rank"])
        for i, c in enumerate(cards, 1):
            key = c.get("key")
            if key in SAFE_TAROTS and c.get("usable"):
                cmds.append(f"pack {i}")
            elif key in ENHANCE_TAROTS and len(plain) >= ENHANCE_TAROTS[key]:
                targets = " ".join(str(t) for t in plain[:ENHANCE_TAROTS[key]])
                cmds.append(f"pack {i} {targets}")
    # Gói Standard / Spectral: bỏ qua cho an toàn
    cmds.append("skip_pack")
    return cmds
