"""Bot chơi Balatro tự động.

Cách chạy:  python main.py            (chơi liên tục, thua thì bắt đầu ván mới)
            python main.py --runs 1   (chơi 1 ván rồi dừng)
            python main.py --speed 8  (tăng tốc hoạt ảnh trong game)
"""
import argparse
import sys
import time

import strategy
from client import GameClient

PACK_STATES = {"TAROT_PACK", "PLANET_PACK", "SPECTRAL_PACK", "STANDARD_PACK", "BUFFOON_PACK"}


def try_commands(client, cmds, blocked):
    """Thử lần lượt các lệnh; trả về lệnh đầu tiên được game chấp nhận."""
    for cmd in cmds:
        if cmd in blocked:
            continue
        if client.act(cmd):
            blocked.clear()
            return cmd
        blocked.add(cmd)
    return None


def main():
    ap = argparse.ArgumentParser(description="Bot chơi Balatro")
    ap.add_argument("--runs", type=int, default=0, help="số ván sẽ chơi (0 = không giới hạn)")
    ap.add_argument("--speed", type=float, default=4, help="tốc độ game (mặc định 4)")
    ap.add_argument("--port", type=int, default=12346)
    ap.add_argument("--endless", action="store_true", help="thắng ante 8 xong chơi tiếp chế độ vô tận")
    args = ap.parse_args()

    client = GameClient(port=args.port)
    print("Đang kết nối tới game...")
    client.connect()
    client.send(f"speed {args.speed}")
    print("Đã kết nối. Bot bắt đầu chơi (Ctrl+C để dừng).")

    runs_done, wins, best_ante = 0, 0, 0
    blocked = set()          # lệnh vừa bị từ chối, tránh lặp vô hạn
    rerolls = 0
    last_state = None

    while True:
        try:
            s = client.wait_ready(timeout=60)
        except TimeoutError as e:
            print(f"(đang chờ game... {e})")
            continue
        st = s["state"]
        if st != last_state:
            blocked.clear()
            if st != "SHOP":
                rerolls = 0
            last_state = st

        if st == "MENU":
            print("\n=== Bắt đầu ván mới ===")
            client.act("start")

        elif st == "GAME_OVER":
            runs_done += 1
            best_ante = max(best_ante, s.get("ante", 0))
            jk = ",".join(j.get("key") or "?" for j in s.get("jokers") or [])
            print(f"RESULT ante={s.get('ante')} round={s.get('round')} blind={(s.get('blind') or {}).get('name')} "
                  f"dollars={s.get('dollars')} fav={strategy.favourite_hand(s)} jokers={jk}")
            print(f"\n*** Thua ở ante {s.get('ante')}, vòng {s.get('round')}. "
                  f"Tổng: {runs_done} ván, {wins} thắng, ante cao nhất {best_ante}")
            if args.runs and runs_done >= args.runs:
                break
            print("\n=== Bắt đầu ván mới ===")
            client.act("start")

        elif st == "WIN":
            wins += 1
            print(f"RESULT WIN ante={s.get('ante')} round={s.get('round')}")
            print(f"\n*** THẮNG ván! (ante {s.get('ante')})")
            if args.endless:
                client.act("continue")
            else:
                runs_done += 1
                best_ante = max(best_ante, s.get("ante", 0))
                if args.runs and runs_done >= args.runs:
                    break
                client.act("start")

        elif st == "BLIND_SELECT":
            print(f"\n[Ante {s.get('ante')}] Vào blind {s.get('blind_on_deck')}  (${s.get('dollars')})")
            client.act("select_blind")

        elif st == "SELECTING_HAND":
            use = strategy.consumable_actions(s)
            if use and try_commands(client, use, blocked):
                continue
            cmds, why = strategy.hand_action(s)
            print(f"  {why}  [tay {s.get('hands_left')}, bỏ {s.get('discards_left')}]")
            if not try_commands(client, cmds, blocked):
                time.sleep(0.5)

        elif st == "ROUND_EVAL":
            client.act("cash_out")

        elif st == "SHOP":
            cmd = try_commands(client, strategy.shop_actions(s, rerolls), blocked)
            if cmd == "reroll":
                rerolls += 1
            if cmd and cmd != "next_round":
                print(f"  Shop: {cmd}  (${s.get('dollars')})")
            elif not cmd:
                time.sleep(0.5)

        elif st in PACK_STATES:
            cmd = try_commands(client, strategy.pack_actions(s), blocked)
            if cmd:
                print(f"  Gói bài: {cmd}")
            else:
                time.sleep(0.5)

        else:
            time.sleep(0.2)

    print(f"\nKết thúc: {runs_done} ván, {wins} thắng, ante cao nhất {best_ante}")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        main()
    except KeyboardInterrupt:
        print("\nĐã dừng bot.")
    except ConnectionError as e:
        print(f"\nMất kết nối: {e}")
