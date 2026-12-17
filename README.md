# Balatro Bot

Bot tự chơi [Balatro](https://www.playbalatro.com/) bằng luật cố định, không dùng LLM.

- `mod/` — mod Lua chạy trong game (nạp bằng [Lovely injector](https://github.com/ethangreen-dev/lovely-injector)).
  Mở cổng TCP `127.0.0.1:12346`, trả trạng thái game dạng JSON và nhận lệnh dạng văn bản.
- `bot/` — chương trình Python đọc trạng thái, tính điểm và ra quyết định. Chỉ dùng thư viện chuẩn.

Đã thử với Balatro 1.0.1o, Lovely 0.10.0, Python 3.14 trên Windows.

## Cài đặt

1. Tải Lovely injector bản Windows (`lovely-x86_64-pc-windows-msvc.zip`) từ
   <https://github.com/ethangreen-dev/lovely-injector/releases> và giải nén `winmm.dll`
   vào thư mục chứa `Balatro.exe`.
2. Chép mod vào `%APPDATA%\Balatro\Mods\BalatroBot`:

   ```powershell
   .\install.ps1 -GameDir "D:\Games\Balatro"
   ```

3. Mở Balatro. Log của Lovely sẽ có dòng `[BalatroBot] listening on 127.0.0.1:12346`.
4. Chạy bot:

   ```powershell
   python bot\main.py --speed 8
   ```

## Tuỳ chọn

| Tham số | Ý nghĩa |
| --- | --- |
| `--runs N` | chơi N ván rồi dừng (mặc định chơi mãi) |
| `--speed X` | tốc độ hoạt ảnh trong game, 0.5–64 (mặc định 4) |
| `--endless` | thắng ante 8 xong chơi tiếp chế độ vô tận |
| `--port P` | cổng của mod (mặc định 12346) |

## Lưu ý

- Bot bắt đầu ván mới bằng bộ bài đang chọn, stake 1, và **ghi đè ván đang chơi dở** của profile hiện tại.
- Nếu profile chưa xong phần hướng dẫn (tutorial), hãy chơi hoặc bỏ qua tutorial trước.
- Mod chỉ nhận một kết nối: mở bot thứ hai sẽ ngắt bot đang chạy.
- Mod không làm gì khi không có bot kết nối. Gỡ hẳn: xoá thư mục `Mods\BalatroBot`
  (và `winmm.dll` nếu không dùng mod khác).

## Bot chơi thế nào

**Đánh bài** (`bot/scoring.py`, `bot/strategy.py`)

- Thử mọi tổ hợp 1–5 lá và ước lượng điểm theo luật của game: cấp tay bài, lá cường hoá,
  edition, seal và khoảng 70 joker (kể cả Blueprint/Brainstorm).
- Đủ điểm qua blind thì đánh. Chưa đủ và còn lượt bỏ thì mô phỏng ngẫu nhiên vài phương án
  bỏ bài (giữ đồng chất, giữ đôi, giữ hướng sảnh) rồi chọn phương án có kỳ vọng cao nhất.
- Khi tay đang đánh chưa đủ qua blind, bot đánh kèm lá rác để rút bài mới mà không tốn lượt bỏ.
- Boss blind: xử lý The Psychic, The Eye, The Mouth và các boss vô hiệu lá bài.

**Cửa hàng**

- Chấm joker bằng mô phỏng: rút ngẫu nhiên các tay bài từ bộ bài hiện tại, so điểm trung bình
  khi có và không có joker đó. Joker kinh tế hoặc tích luỹ dần dùng bảng `JOKER_SCORE`.
- Khi đầy chỗ, bán joker đóng góp ít nhất nếu hàng mới tốt hơn rõ rệt.
- Giữ tiền ăn lãi từ ante 2, phần dư dùng để đổi hàng, mua voucher và gói bài.
- Luôn mua hành tinh của tay bài đang đánh nhiều nhất.

**Chưa làm**

- Bỏ qua blind để lấy tag, gói Standard/Spectral, tarot đổi chất hoặc xoá bài.
- Sắp xếp lại vị trí joker (nên Blueprint mua về chỉ có tác dụng nếu tình cờ đứng đúng chỗ).
- Hiệu ứng riêng của các boss còn lại (The Needle, The Flint, The Arm...).

Chỉnh chiến thuật trong `bot/strategy.py`: `JOKER_SCORE`, `SIM_KEYS`, `_reserve`, `shop_actions`.

## Giao thức

Gửi một dòng, nhận một dòng JSON. Chỉ số bắt đầu từ 1.

| Lệnh | Tác dụng |
| --- | --- |
| `state` | trạng thái game đầy đủ; `ready` cho biết game đang chờ thao tác |
| `play i…` / `discard i…` | đánh / bỏ các lá ở vị trí i trên tay |
| `select_blind` | vào blind hiện tại |
| `cash_out` | nhận tiền cuối vòng |
| `buy i` / `buy_voucher i` / `buy_booster i` | mua trong cửa hàng |
| `reroll` / `next_round` | đổi hàng / rời cửa hàng |
| `pack i [lá trên tay…]` / `skip_pack` | chọn lá trong gói bài / bỏ qua |
| `use i [lá trên tay…]` | dùng lá tiêu hao |
| `sell_joker i` | bán joker |
| `start` / `continue` | ván mới / tiếp tục sau khi thắng |
| `speed x` | tốc độ game |

## Ghi chú

Dự án không chứa tệp nào của game. Balatro thuộc bản quyền của LocalThunk và Playstack.
