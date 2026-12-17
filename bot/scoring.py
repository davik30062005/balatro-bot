"""Nhận diện tay bài poker và ước lượng điểm theo luật Balatro.

Đây là ước lượng: các joker phổ biến được tính đúng, joker lạ bị bỏ qua
(nên điểm thật thường >= điểm ước lượng).
"""
from collections import Counter
from itertools import combinations

# Giá trị cơ bản cấp 1, dùng khi không có dữ liệu cấp tay bài từ game
BASE = {
    "Flush Five": (160, 16), "Flush House": (140, 14), "Five of a Kind": (120, 12),
    "Straight Flush": (100, 8), "Four of a Kind": (60, 7), "Full House": (40, 4),
    "Flush": (35, 4), "Straight": (30, 4), "Three of a Kind": (30, 3),
    "Two Pair": (20, 2), "Pair": (10, 2), "High Card": (5, 1),
}

SUITS = ("Spades", "Hearts", "Clubs", "Diamonds")
SUIT_JOKERS = {"j_greedy_joker": "Diamonds", "j_lusty_joker": "Hearts",
               "j_wrathful_joker": "Spades", "j_gluttenous_joker": "Clubs"}
FIB = {14, 2, 3, 5, 8}


def is_stone(c):
    return c.get("key") == "m_stone"


def is_wild(c):
    return c.get("key") == "m_wild"


def chip_value(c):
    if is_stone(c):
        return 50
    r = c["rank"]
    return 11 if r == 14 else min(r, 10)


def _straight_ranks(ranks, need, gap):
    """Trả về tập rank tạo thành sảnh dài >= need (gap=True: joker Shortcut), hoặc None."""
    rs = set(ranks)
    if 14 in rs:
        rs.add(1)
    best = None
    ordered = sorted(rs)
    for start in ordered:
        run = [start]
        cur = start
        while True:
            if cur + 1 in rs:
                cur += 1
            elif gap and cur + 2 in rs:
                cur += 2
            else:
                break
            run.append(cur)
        if len(run) >= need and (best is None or len(run) > len(best)):
            best = run
    if not best:
        return None
    return {14 if r == 1 else r for r in best}


def classify(cards, jokers=frozenset()):
    """Trả về (tên tay bài, danh sách chỉ số lá ghi điểm, tập các loại tay bài 'chứa trong')."""
    four = "j_four_fingers" in jokers
    need = 4 if four else 5
    smeared = "j_smeared" in jokers

    normal = [i for i, c in enumerate(cards) if not is_stone(c)]
    stones = [i for i, c in enumerate(cards) if is_stone(c)]
    by_rank = {}
    for i in normal:
        by_rank.setdefault(cards[i]["rank"], []).append(i)
    groups = sorted(by_rank.items(), key=lambda kv: (-len(kv[1]), -kv[0]))
    counts = [len(g) for _, g in groups]

    # Thùng
    flush_idx = None
    for suit in SUITS:
        def match(c):
            if is_wild(c):
                return True
            if smeared:
                red = ("Hearts", "Diamonds")
                return (c["suit"] in red) == (suit in red)
            return c["suit"] == suit
        idx = [i for i in normal if match(cards[i])]
        if len(idx) >= need:
            flush_idx = idx
            break

    # Sảnh
    straight_idx = None
    if len(by_rank) >= need:
        sr = _straight_ranks(by_rank.keys(), need, "j_shortcut" in jokers)
        if sr:
            straight_idx = [i for i in normal if cards[i]["rank"] in sr]

    contains = {"High Card"}
    if counts and counts[0] >= 2:
        contains.add("Pair")
    if counts and counts[0] >= 3:
        contains.add("Three of a Kind")
    if counts and counts[0] >= 4:
        contains.add("Four of a Kind")
    if len(counts) >= 2 and counts[1] >= 2:
        contains.add("Two Pair")
    if len(counts) >= 2 and counts[0] >= 3 and counts[1] >= 2:
        contains.update(("Full House", "Two Pair"))
    if flush_idx:
        contains.add("Flush")
    if straight_idx:
        contains.add("Straight")

    g = [idx for _, idx in groups]
    if counts and counts[0] >= 5 and flush_idx:
        name, scoring = "Flush Five", g[0]
    elif "Full House" in contains and flush_idx:
        name, scoring = "Flush House", g[0] + g[1]
    elif counts and counts[0] >= 5:
        name, scoring = "Five of a Kind", g[0]
    elif flush_idx and straight_idx:
        name, scoring = "Straight Flush", sorted(set(flush_idx) | set(straight_idx))
    elif "Four of a Kind" in contains:
        name, scoring = "Four of a Kind", g[0]
    elif "Full House" in contains:
        name, scoring = "Full House", g[0] + g[1]
    elif flush_idx:
        name, scoring = "Flush", flush_idx
    elif straight_idx:
        name, scoring = "Straight", straight_idx
    elif "Three of a Kind" in contains:
        name, scoring = "Three of a Kind", g[0]
    elif "Two Pair" in contains:
        name, scoring = "Two Pair", g[0] + g[1]
    elif "Pair" in contains:
        name, scoring = "Pair", g[0]
    else:
        name, scoring = "High Card", (g[0][:1] if g else [])

    if "j_splash" in jokers:
        scoring = list(range(len(cards)))
    else:
        scoring = sorted(set(scoring) | set(stones))
    return name, scoring, contains


def _num(x, default=0.0):
    return x if isinstance(x, (int, float)) else default


def score_play(played, held, ctx):
    """Ước lượng điểm khi đánh `played`, với `held` là các lá còn lại trên tay.

    ctx: dict gồm jokers (list từ game), joker_keys (set), hand_levels, discards_left,
         deck_count, dollars.
    Trả về (điểm, tên tay bài).
    """
    jk = ctx["joker_keys"]
    name, scoring, contains = classify(played, jk)
    lv = ctx["hand_levels"].get(name)
    chips, mult = (lv["chips"], lv["mult"]) if lv else BASE[name]
    pareidolia = "j_pareidolia" in jk

    def face(c):
        return not is_stone(c) and (pareidolia or c["rank"] in (11, 12, 13))

    def suit_is(c, suit):
        if is_stone(c):
            return False
        return is_wild(c) or c["suit"] == suit

    first_face_done = False
    for i in scoring:
        c = played[i]
        if c.get("debuff"):
            continue
        reps = 2 if c.get("seal") == "Red" else 1
        if "j_hanging_chad" in jk and i == scoring[0]:
            reps += 2
        if "j_sock_and_buskin" in jk and face(c):
            reps += 1
        if "j_hack" in jk and not is_stone(c) and c["rank"] in (2, 3, 4, 5):
            reps += 1
        if "j_dusk" in jk and ctx.get("hands_left") == 1:
            reps += 1
        for _ in range(reps):
            chips += chip_value(c)
            key = c.get("key")
            if key == "m_bonus":
                chips += 30
            elif key == "m_mult":
                mult += 4
            elif key == "m_lucky":
                mult += 4            # kỳ vọng 1/5 * 20
            elif key == "m_glass":
                mult *= 2
            ed = c.get("edition")
            if ed == "foil":
                chips += 50
            elif ed == "holo":
                mult += 10
            elif ed == "polychrome":
                mult *= 1.5
            # joker kích hoạt theo từng lá ghi điểm
            for j in ctx["jokers"]:
                k = j.get("key")
                if j.get("debuff"):
                    continue
                if k in SUIT_JOKERS and suit_is(c, SUIT_JOKERS[k]):
                    mult += 3
                elif k == "j_scary_face" and face(c):
                    chips += 30
                elif k == "j_smiley" and face(c):
                    mult += 5
                elif k == "j_arrowhead" and suit_is(c, "Spades"):
                    chips += 50
                elif k == "j_onyx_agate" and suit_is(c, "Clubs"):
                    mult += 7
                elif k == "j_bloodstone" and suit_is(c, "Hearts"):
                    mult *= 1.25     # kỳ vọng 1/2 * x1.5
                elif k == "j_photograph" and face(c) and not first_face_done:
                    mult *= 2
                elif k == "j_triboulet" and not is_stone(c) and c["rank"] in (12, 13):
                    mult *= 2
                elif not is_stone(c):
                    r = c["rank"]
                    if k == "j_fibonacci" and r in FIB:
                        mult += 8
                    elif k == "j_even_steven" and r <= 10 and r % 2 == 0:
                        mult += 4
                    elif k == "j_odd_todd" and (r == 14 or (r <= 9 and r % 2 == 1)):
                        chips += 31
                    elif k == "j_scholar" and r == 14:
                        chips += 20
                        mult += 4
                    elif k == "j_walkie_talkie" and r in (10, 4):
                        chips += 10
                        mult += 4
            if face(c):
                first_face_done = True

    # hiệu ứng lá giữ trên tay
    for c in held:
        if c.get("debuff"):
            continue
        reps = 2 if c.get("seal") == "Red" else 1
        if "j_mime" in jk:
            reps += 1
        for _ in range(reps):
            if c.get("key") == "m_steel":
                mult *= 1.5
            if not is_stone(c):
                if "j_baron" in jk and c["rank"] == 13:
                    mult *= 1.5
                if "j_shoot_the_moon" in jk and c["rank"] == 12:
                    mult += 13

    if "j_raised_fist" in jk:
        lows = [c for c in held if not is_stone(c)]
        if lows:
            low = min(lows, key=lambda c: c["rank"])
            if not low.get("debuff"):
                mult += 2 * chip_value(low)

    # joker độc lập, theo thứ tự trái sang phải
    for j in ctx["jokers"]:
        if j.get("debuff"):
            continue
        k = j.get("key")
        ed = j.get("edition")
        if ed == "foil":
            chips += 50
        elif ed == "holo":
            mult += 10

        typ = j.get("type")
        if typ:                                   # Jolly, Sly, The Duo...
            if typ in contains:
                mult += _num(j.get("t_mult"))
                chips += _num(j.get("t_chips"))
                if _num(j.get("x_mult"), 1) > 1:
                    mult *= j["x_mult"]
        elif k == "j_half":
            if len(played) <= 3:
                mult += 20
        elif k == "j_banner":
            chips += 30 * ctx["discards_left"]
        elif k == "j_mystic_summit":
            if ctx["discards_left"] == 0:
                mult += 15
        elif k == "j_abstract":
            mult += 3 * ctx.get("n_jokers", len(ctx["jokers"]))
        elif k == "j_stencil":
            empty = ctx.get("joker_limit", 5) - ctx.get("n_jokers", 0) + ctx.get("n_stencil", 1)
            if empty > 1:
                mult *= empty
        elif k == "j_acrobat":
            if ctx.get("hands_left") == 1:
                mult *= 3
        elif k == "j_bootstraps":
            mult += 2 * (max(0, ctx["dollars"]) // 5)
        elif k == "j_steel_joker":
            mult *= 1 + 0.2 * ctx.get("steel", 0)
        elif k == "j_stone":
            chips += 25 * ctx.get("stone", 0)
        elif k == "j_erosion":
            mult += 4 * max(0, 52 - ctx.get("full_deck", 52))
        elif k == "j_seeing_double":
            sc = [played[i] for i in scoring if not played[i].get("debuff")]
            if any(suit_is(c, "Clubs") for c in sc) and any(
                    not is_stone(c) and (is_wild(c) or c["suit"] != "Clubs") for c in sc):
                mult *= 2
        elif k == "j_gros_michel":
            mult += 15
        elif k == "j_cavendish":
            mult *= 3
        elif k == "j_misprint":
            mult += 11
        elif k == "j_stuntman":
            chips += 250
        elif k == "j_blue_joker":
            chips += 2 * ctx["deck_count"]
        elif k == "j_bull":
            chips += 2 * max(0, ctx["dollars"])
        elif k == "j_supernova":
            mult += _num((lv or {}).get("played")) + 1
        elif k == "j_blackboard":
            if all(is_stone(c) or is_wild(c) or c["suit"] in ("Spades", "Clubs") for c in held):
                mult *= 3
        elif k == "j_flower_pot":
            if len(played) >= 4 and all(any(suit_is(played[i], s) for i in scoring) for s in SUITS):
                mult *= 3
        elif k in ("j_square", "j_castle", "j_wee", "j_runner", "j_ice_cream"):
            ex = j.get("extra")
            chips += _num(ex.get("chips")) if isinstance(ex, dict) else 0
        else:
            # joker tích luỹ chung: Joker, Green Joker, Popcorn, Hologram, Ramen...
            mult += _num(j.get("mult"))
            if _num(j.get("x_mult"), 1) > 1:
                mult *= j["x_mult"]

        if ed == "polychrome":
            mult *= 1.5

    return chips * mult, name


def score_combo(hand, combo, ctx):
    cs = set(combo)
    return score_play([hand[i] for i in combo],
                      [c for i, c in enumerate(hand) if i not in cs], ctx)


def all_plays(hand, ctx, sizes=(1, 2, 3, 4, 5), allowed=None):
    """Mọi cách đánh: danh sách (điểm, tổ hợp chỉ số 0-based, tên tay bài)."""
    out = []
    n = len(hand)
    for size in sizes:
        if size > n:
            break
        for combo in combinations(range(n), size):
            s, name = score_combo(hand, combo, ctx)
            if allowed is None or allowed(name):
                out.append((s, combo, name))
    return out


def best_play(hand, ctx, sizes=(1, 2, 3, 4, 5), allowed=None):
    """Tìm tổ hợp lá có điểm ước lượng cao nhất. Trả về (điểm, [chỉ số 0-based], tên)."""
    plays = all_plays(hand, ctx, sizes, allowed)
    if not plays:
        return (-1.0, [], "")
    s, combo, name = max(plays, key=lambda t: t[0])
    return (s, list(combo), name)


def _copy_target(raw, idx, depth=0):
    """Joker mà Blueprint/Brainstorm ở vị trí idx thực sự sao chép (None nếu không có)."""
    if depth > 6 or not (0 <= idx < len(raw)):
        return None
    k = raw[idx].get("key")
    if k == "j_blueprint":
        return _copy_target(raw, idx + 1, depth + 1)
    if k == "j_brainstorm":
        return None if idx == 0 else _copy_target(raw, 0, depth + 1)
    return raw[idx]


def make_ctx(state):
    raw = state.get("jokers") or []
    jokers = []
    for i, j in enumerate(raw):
        k = j.get("key")
        tgt = None
        if k == "j_blueprint":
            tgt = _copy_target(raw, i + 1)
        elif k == "j_brainstorm" and i != 0:
            tgt = _copy_target(raw, 0)
        jokers.append(dict(tgt, edition=j.get("edition"), debuff=j.get("debuff")) if tgt else j)
    cards = (state.get("deck") or []) + (state.get("hand") or [])
    return {
        "n_jokers": len(raw),
        "n_stencil": sum(1 for j in raw if j.get("key") == "j_stencil"),
        "joker_limit": state.get("joker_limit") or 5,
        "hands_left": state.get("hands_left", 4),
        "full_deck": len(cards),
        "steel": sum(1 for c in cards if c.get("key") == "m_steel"),
        "stone": sum(1 for c in cards if c.get("key") == "m_stone"),
        "jokers": jokers,
        "joker_keys": frozenset(j.get("key") for j in jokers if not j.get("debuff")),
        "hand_levels": state.get("hand_levels") or {},
        "discards_left": state.get("discards_left", 0),
        "deck_count": len(state.get("deck") or []),
        "dollars": state.get("dollars", 0),
    }


def rank_counts(hand):
    return Counter(c["rank"] for c in hand if not is_stone(c))
