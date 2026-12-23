# MCKit, bộ công cụ xây dựng cho Minecraft

[English](README.md) · [Website](https://salyys1.github.io/minecraftkit/vi/) · [Showcase](https://salyys1.github.io/minecraftkit/vi/showcase.html) · [npm](https://www.npmjs.com/package/minecraftkit) · [Bản phát hành](https://github.com/SalyyS1/minecraftkit/releases)

Bộ skill và công cụ giúp trợ lý AI như Claude Code và Codex làm map, plugin, shader, resource pack và model Minecraft chạy được thật trong game. Tác giả: SalyVn / Salyyy. Trước đây dự án tên là MinecraftKit; repo, gói npm và lệnh cài vẫn mang tên `minecraftkit`.

Muốn làm game Roblox? [RBXKit](rbxkit/README.vi.md) cũng nằm trong repo này, có [website riêng](https://salyys1.github.io/minecraftkit/roblox/vi/) và [cách cài riêng](https://salyys1.github.io/minecraftkit/roblox/vi/install/).

[![Bốn đảo spawn quay trong Minecraft](site/media/map/spring-island.webp)](https://salyys1.github.io/minecraftkit/vi/map.html)

## Bắt đầu

```bash
npx minecraftkit
```

Chạy một dòng, một lần. Trên Windows, hãy gõ trong Command Prompt (bấm Start, gõ `cmd`): PowerShell trên máy mới thường chặn `npx`, nếu dùng PowerShell thì gõ `npx.cmd minecraftkit`. Nó tự tìm Claude Code hoặc Codex, cài kit và tải thứ máy còn thiếu. Sau đó cứ nói với trợ lý:

```text
Dùng MCKit làm cho mình khu spawn đền cổ trong rừng cho server Minecraft. Cho mình xem ảnh trước nhé.
```

Rồi nói tiếp như bình thường: "cho xem đi", "tối hơn chút", "quay lại như cũ", "thêm shop", "cho vào chơi thử", "đưa lên server của mình". Bạn không phải gõ thêm lệnh nào. [Cách dùng](https://salyys1.github.io/minecraftkit/vi/start.html)

![Chín hòn đảo spawn, mỗi đảo dựng từ một câu](site/media/start/themes.webp)

Chín bản đầu tiên, mỗi bản từ một câu: "hội an phố cổ đèn lồng", "sv tu tiên có tông môn", "bệnh viện bỏ hoang". Kit có sẵn 25 bối cảnh; ngoài ra trợ lý tự chọn cái gần nhất rồi dựng nốt phần còn lại.

Muốn mở cả server mà chưa biết bắt đầu từ đâu? Nói "làm cho mình sv sinh tồn chơi với 20 đứa bạn". Kit biết 67 kiểu server và nói rõ phần nào chưa làm được. [Mười một bước từ ý tưởng tới lúc mở cửa](https://salyys1.github.io/minecraftkit/vi/server.html)

Dự án mới được làm cho Minecraft 26.3, vẫn dùng được 1.21.11. Server cũ thì chuyển lên từng bước, thử trên bản sao trước.

## Cho người lạ chơi thử trước đã

[![Tí, 11 tuổi, nhặt được món kho báu đầu tiên trên cầu](site/media/player/ti.webp)](https://salyys1.github.io/minecraftkit/vi/player.html)

Nói "cho người lạ chơi thử map của mình". Một đứa trẻ nóng vội, một người thích tám hay một người mới chơi bằng điện thoại sẽ vào bản sao của map, thích gì làm nấy, rồi kể lại chỗ nào không hiểu. [Cách hoạt động](https://salyys1.github.io/minecraftkit/vi/player.html)

## Các skill

Skill nào cũng có một sản phẩm mẫu tải về được, kèm mã nguồn.

| Skill | Dùng để | Ví dụ |
|---|---|---|
| `mc-map` | Spawn, sảnh, đấu trường, đảo, schematic, chiều không gian | [Bốn spawn theo mùa](https://salyys1.github.io/minecraftkit/vi/map.html) |
| `mc-shader` | Core shader, hiệu ứng màn hình, pack Iris | [Shader Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/shader.html) |
| `mc-model` | Model và animation Blockbench | [Năm model có animation](https://salyys1.github.io/minecraftkit/vi/model.html) |
| `mc-pack` | Texture, model vật phẩm, font, công thức, loot | [Resource pack Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/pack.html) |
| `mc-rpg` | Class, chiến đấu, nhiệm vụ, boss | [SeasonBlades và SeasonQuests](https://salyys1.github.io/minecraftkit/vi/rpg.html) |
| `mc-mythic` | Cấu hình MythicMobs, ModelEngine, MMOItems, Crucible, Nexo: viết mới, kiểm lỗi, sửa | [Năm boss cho MythicMobs và ModelEngine](https://salyys1.github.io/minecraftkit/vi/mythic.html) |
| `mc-dialog` | Menu và biểu mẫu có sẵn trong game, không cần mod | [Dialog Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/dialog.html) |
| `mc-build` | Dự án plugin build được, có test, phát hành được | [Mẫu dự án plugin Paper](https://salyys1.github.io/minecraftkit/vi/build.html) |
| `mc-core` | Nền tảng, phiên bản, loader | [SeasonCore: một tính năng, ba nền tảng](https://salyys1.github.io/minecraftkit/vi/core.html) |
| `mc-core` với Minestom | Server viết riêng cho một trò chơi, không cần Paper | [Petal Rush](https://salyys1.github.io/minecraftkit/vi/minestom.html) |
| `mc-client` | Thứ riêng một người chơi thấy: block giả, hologram, camera | [SeasonLens: mỗi người chơi một mùa](https://salyys1.github.io/minecraftkit/vi/client.html) |
| `mc-protocol` | Packet và codec | [PacketScope: xem packet của chính bạn](https://salyys1.github.io/minecraftkit/vi/protocol.html) |
| `mc-nms` | Mã nội bộ của server, tách sau lớp adapter an toàn | [NmsBridge: dùng NMS mà không để lan ra ngoài](https://salyys1.github.io/minecraftkit/vi/nms.html) |
| `mc-bot` | Bot kiểm thử server | [Diễu hành Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/bot.html) |
| `mc-qa` | Báo cáo đạt hay không đạt cho plugin | [Báo cáo kiểm thử plugin](https://salyys1.github.io/minecraftkit/vi/qa.html) |
| `mc-ops` | Hosting, sao lưu, triển khai | [Bộ vận hành server Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/ops.html) |
| `mc-suite` | Bảy công cụ dòng lệnh đi kèm trong một lần chạy | [Dây chuyền Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/suite.html) |

Trong Claude Code có sẵn lệnh tương ứng, ví dụ `/mc:map`.

## Những thứ khác làm bằng kit

- [Năm trận boss và Vua Nhầy](https://salyys1.github.io/minecraftkit/vi/bosses.html), kèm plugin điều khiển trận đấu
- [Chín bầu trời](https://salyys1.github.io/minecraftkit/vi/sky.html), gõ một lệnh là đổi, không cần mod hay shader
- [Vũ khí chuyển động ngay trên tay và chiếc rương nổ tung](https://salyys1.github.io/minecraftkit/vi/hands.html)
- [Sáu kill effect](https://salyys1.github.io/minecraftkit/vi/kills.html), trong đó có một con mèo khổng lồ
- [Cutscene](https://salyys1.github.io/minecraftkit/vi/cutscene.html): bay một vòng quanh spawn, và cảnh boss ra mắt
- [Công trình hoang dã](https://salyys1.github.io/minecraftkit/vi/wild.html) tự mọc ở vùng đất mới
- [Minimap, waypoint và tủ đồ](https://salyys1.github.io/minecraftkit/vi/hud.html) cho người chơi không cài mod
- [Giao diện pixel](https://salyys1.github.io/minecraftkit/vi/interface.html) cho màn hình ESC, menu, HUD, và [Mộc](https://salyys1.github.io/minecraftkit/vi/font.html), font chữ riêng của kit

## Công cụ MCP

Không bắt buộc. MCP server cho phép trợ lý kiểm tra pack, render model, soi plugin, tra API và chạy bot. Cần Python 3.10 trở lên.

```json
{
  "mcpServers": {
    "minecraftkit": { "command": "npx", "args": ["-y", "minecraftkit", "mcp"] }
  }
}
```

[Danh sách công cụ](https://salyys1.github.io/minecraftkit/vi/tools.html)

## Giấy phép

Được dùng, sửa và chia sẻ miễn phí, kể cả trên server có kiếm tiền. Có hai điều kiện:

1. **Ghi nguồn:** `MCKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit`
2. **Không bán lại file**, dù đã sửa hay chưa, dù bán lẻ hay gộp trong pack, map, plugin hoặc bộ setup trả phí.

Bán vật phẩm, model hay rank bên trong server của bạn thì được. Thứ bạn tự thiết kế bằng bộ công cụ là của bạn. Những gì server được bán vẫn phải theo [EULA của Minecraft](https://www.minecraft.net/eula).

Văn bản pháp lý: [LICENSE](LICENSE) cho mã nguồn (PolyForm Noncommercial 1.0.0 kèm quyền dùng thương mại), [LICENSE-ASSETS](LICENSE-ASSETS) cho map, hình ảnh và tài liệu (CC BY-NC 4.0 kèm cùng quyền đó).

Đây không phải sản phẩm Minecraft chính thức, không được Mojang hay Microsoft phê duyệt và không liên kết với họ. Đọc [NOTICE.md](NOTICE.md) trước khi phân phối lại dữ liệu API.
