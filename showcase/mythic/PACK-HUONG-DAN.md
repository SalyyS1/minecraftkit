# Năm con boss cho MythicMobs và ModelEngine

Orzhakar rồng bão, Khorundal khổng lồ đền cổ, Đèn Đỏ gã khổng lồ công trường, Sừng Trăng tướng quân trâu, Krakemund Vua Kẹp Hạt Dẻ.
Mỗi con sáu skill, biến hình khi còn nửa máu, có vệt đỏ trên đất báo trước mỗi đòn, có thanh máu boss và đồ rơi. Mọi thứ trong thư mục này do MCKit
làm; không kèm plugin.

Bạn cần có sẵn: **MythicMobs Premium 5.14**, **ModelEngine R4.2**, Paper 1.21.11.

## Cài đặt

1. Chép `plugins/MythicMobs/packs/MCKitBosses` vào đúng chỗ đó trên server. Model nằm sẵn bên trong, ModelEngine tự tìm thấy.
2. Muốn tên tiếng Việt thì chép nội dung thư mục `tieng-viet/` đè lên.
3. Khởi động lại server. ModelEngine sẽ tạo `plugins/ModelEngine/resource pack.zip`. Có Nexo thì Nexo tự gộp; không có thì bạn gửi file zip đó cho người chơi.
4. Chuyển sang chế độ sinh tồn, đứng chỗ đất phẳng trống khoảng 20 block, gõ: `/mm mobs spawn Khorundal`

| Boss | Tên dùng trong lệnh |
|---|---|
| Orzhakar, Cơn Bão Phá Xiềng | `Orzhakar` |
| Khorundal, Kẻ Canh Giữ Mặt Trời Ngủ Quên | `Khorundal` |
| Đèn Đỏ | `RedLight` |
| Sừng Trăng | `CrescentHorn` |
| Krakemund, Vua Kẹp Hạt Dẻ | `Krakemund` |

Dọn sân: `/mm mobs killall`.

## Chỉnh sửa

- **Máu, tốc độ, thanh boss:** `Mobs/boss_*.yml`. Khorundal vốn có 1200 máu, nhưng game chỉ cho tối đa 1024 cho đến khi bạn tăng
  `settings.attribute.maxHealth.max` trong `spigot.yml`.
- **Sát thương, độ đẩy, hiệu ứng:** các skill nhỏ có đuôi `..._Damage` trong `Skills/boss_*.yml`. **Bao lâu ra một lần:** `Cooldown`. **Khoảng nghỉ giữa các skill:** `gcd{ticks=...}`.
- **Kích thước vùng đánh:** phải sửa ở hai chỗ là vệt báo (`summon{type=MCKitBosses_Warning_...}`) và targeter của đòn đánh. Hoặc sửa số trong file boss của
  bộ kit rồi cho `mythic_kit.py boss` xuất lại cả gói.
- **Đồ rơi:** `DropTables/boss_*.yml`. Dùng được đồ của plugin khác: `mmoitems{type=SWORD;id=TEN} 1 0.1`, `nexo TEN 1 0.1`.
- **Cho boss đứng cố định một phòng:** `/mm spawners create BossRoom Khorundal`, rồi `/mm spawners set BossRoom cooldown 3600` và `leashrange 24`.

Bạn được dùng và sửa model, config trên server của mình, kể cả server có thu tiền. Nhớ để lại dòng ghi công ở chỗ mọi người tìm thấy:
*MCKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit*. Không được bán lại các file này, dù đã sửa hay chưa.
