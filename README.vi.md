# MinecraftKit

[English](README.md) · [Website](https://salyys1.github.io/minecraftkit/vi/) · [Showcase](https://salyys1.github.io/minecraftkit/vi/showcase.html) · [npm](https://www.npmjs.com/package/minecraftkit) · [Bản phát hành](https://github.com/SalyyS1/minecraftkit/releases)

Bộ skill và công cụ giúp trợ lý AI như Claude Code và Codex làm map, plugin, shader, resource pack và model Minecraft chạy được thật trong game. Tác giả: SalyVn / Salyyy.

[![Bốn đảo spawn quay trong Minecraft](site/media/map/spring-island.webp)](https://salyys1.github.io/minecraftkit/vi/map.html)

## Cài đặt

Cần Node.js 18 trở lên.

```bash
npx minecraftkit install --target claude
```

Dùng Codex thì đổi thành `--target codex`, dùng cả hai thì `--target both`. Mở lại trợ lý rồi yêu cầu bằng lời bình thường:

```text
Dùng mc-map dựng spawn sa mạc nhỏ có chợ và ốc đảo. Paper 1.21.11.
```

[Hướng dẫn đầy đủ](https://salyys1.github.io/minecraftkit/vi/start.html), gồm cả cách cài không cần Node.js.

## Các skill

Skill nào cũng có một sản phẩm mẫu tải về được, kèm mã nguồn.

| Skill | Dùng để | Ví dụ |
|---|---|---|
| `mc-map` | Spawn, sảnh, đấu trường, đảo, schematic, chiều không gian | [Bốn spawn theo mùa](https://salyys1.github.io/minecraftkit/vi/map.html) |
| `mc-shader` | Core shader, hiệu ứng màn hình, pack Iris | [Shader Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/shader.html) |
| `mc-model` | Model và animation Blockbench | [Năm model có animation](https://salyys1.github.io/minecraftkit/vi/model.html) |
| `mc-pack` | Texture, model vật phẩm, font, công thức, loot | [Gói tài nguyên Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/pack.html) |
| `mc-rpg` | Class, chiến đấu, nhiệm vụ, boss | [SeasonBlades và SeasonQuests](https://salyys1.github.io/minecraftkit/vi/rpg.html) |
| `mc-dialog` | Menu và biểu mẫu có sẵn trong game, không cần mod | [Hộp thoại Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/dialog.html) |
| `mc-build` | Dự án plugin build được, có test, phát hành được | [Mẫu dự án plugin Paper](https://salyys1.github.io/minecraftkit/vi/build.html) |
| `mc-core` | Nền tảng, phiên bản, loader | [SeasonCore: một tính năng, ba nền tảng](https://salyys1.github.io/minecraftkit/vi/core.html) |
| `mc-client` | Thứ riêng một người chơi thấy: block giả, hologram, camera | [SeasonLens: mỗi người chơi một mùa](https://salyys1.github.io/minecraftkit/vi/client.html) |
| `mc-protocol` | Packet và codec | [PacketScope: xem packet của chính bạn](https://salyys1.github.io/minecraftkit/vi/protocol.html) |
| `mc-nms` | Mã nội bộ của server, tách sau lớp adapter an toàn | [NmsBridge: dùng NMS mà không để lan ra ngoài](https://salyys1.github.io/minecraftkit/vi/nms.html) |
| `mc-bot` | Bot kiểm thử server | [Diễu hành Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/bot.html) |
| `mc-qa` | Báo cáo đạt hay không đạt cho plugin | [Báo cáo kiểm thử plugin](https://salyys1.github.io/minecraftkit/vi/qa.html) |
| `mc-ops` | Hosting, sao lưu, triển khai | [Bộ vận hành server Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/ops.html) |
| `mc-suite` | Bảy công cụ dòng lệnh đi kèm trong một lần chạy | [Dây chuyền Bốn Mùa](https://salyys1.github.io/minecraftkit/vi/suite.html) |

Trong Claude Code có sẵn lệnh tương ứng, ví dụ `/mc:map`.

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

Bạn được dùng, sửa và chia sẻ MinecraftKit cho mục đích **phi thương mại**, với điều kiện **ghi nguồn**.

- Mã chương trình, shader và plugin: [PolyForm Noncommercial 1.0.0](LICENSE)
- Map, hình ảnh và tài liệu: [CC BY-NC 4.0](LICENSE-ASSETS)
- Dòng ghi nguồn: `MinecraftKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit`

Thứ bạn tự viết hoặc tự thiết kế bằng bộ công cụ là của bạn. Phần lấy từ bộ công cụ nằm trong đó, như code shader, file mẫu hay hình có sẵn, vẫn theo hai giấy phép trên. Muốn dùng cho mục đích thương mại, kể cả sản phẩm để bán, hãy hỏi trước bằng một [issue trên GitHub](https://github.com/SalyyS1/minecraftkit/issues).

Đây không phải sản phẩm Minecraft chính thức, không được Mojang hay Microsoft phê duyệt và không liên kết với họ. Đọc [NOTICE.md](NOTICE.md) trước khi phân phối lại dữ liệu API.
