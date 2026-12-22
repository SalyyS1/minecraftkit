# Bắt đầu

Bạn cần Claude Code hoặc Codex, và Node.js 18 trở lên. Cài kit không mất phí.

## 1. Cài skill

```bash
npx minecraftkit install --target claude
```

Dùng Codex thì đổi thành `--target codex`, dùng cả hai thì `--target both`. Cài xong hãy mở lại trợ lý. Kiểm tra bằng:

```bash
npx minecraftkit doctor
```

Không có Node.js? Tự chép file:

```bash
git clone https://github.com/SalyyS1/minecraftkit.git
mkdir -p ~/.claude/skills
cp -r minecraftkit ~/.claude/skills/minecraftkit
cp -r minecraftkit/skill-wrappers/* ~/.claude/skills/
```

## 2. Yêu cầu một thứ gì đó

Cứ viết bằng lời bình thường, trợ lý tự chọn skill. Muốn chỉ định thì gọi thẳng tên skill.

```text
Dùng mc-map dựng spawn sa mạc nhỏ có chợ và ốc đảo.
```

```text
Server mình chạy Paper 1.21.11. Làm plugin nhiệm vụ hằng ngày, hiện bằng dialog.
```

```text
Kiểm tra plugin này có chạy được Folia không: ./build/libs/shop.jar
```

Một yêu cầu tốt nói rõ ba điều: phiên bản Minecraft, chạy ở đâu (Paper, Fabric, vanilla) và thế nào là đạt. Chỗ nào không quan trọng thì cứ để trợ lý quyết.

| Bạn muốn | Skill |
|---|---|
| Spawn, sảnh, đấu trường, cảnh quan | [mc-map](map-building.md) |
| Lá đung đưa, bầu trời mới, mặt nước, hiệu ứng màn hình | [mc-shader](shaders-and-rendering.md) |
| Model và animation Blockbench | [mc-model](model-craft-playbook.md) |
| Texture, model vật phẩm, font, công thức, loot | [mc-pack](resource-and-data-packs.md) |
| Class, kỹ năng, boss, nhiệm vụ | [mc-rpg](rpg-feature-design.md) |
| Menu và biểu mẫu không cần mod | [mc-dialog](dialogs-and-client-actions.md) |
| Dự án plugin build được, có test, phát hành được | [mc-build](plugin-build-and-shipping.md) |
| Chọn đúng nền tảng, phiên bản, loader | [mc-core](core-platforms-and-versions.md) |
| Thứ chỉ một người chơi nhìn thấy | [mc-client](client-and-projection.md) |
| Packet | [mc-protocol](packets-and-protocols.md) |
| Mã nội bộ của server | [mc-nms](nms-and-mappings.md) |
| Bot kiểm thử server | [mc-bot](autonomous-bot-qa.md) |
| Báo cáo đạt hay không đạt cho plugin | [mc-qa](end-to-end-qa-pipeline.md) |
| Hosting, sao lưu, triển khai | [mc-ops](hosting-vps-sftp-ops.md) |

## 3. Thêm công cụ MCP (không bắt buộc)

Skill là phần hướng dẫn. MCP server thêm các công cụ để trợ lý chạy trực tiếp: kiểm tra resource pack, render model, soi plugin, điều khiển bot. Cần Python 3.10 trở lên. Thêm đoạn này vào `.mcp.json` trong thư mục dự án:

```json
{
  "mcpServers": {
    "minecraftkit": {
      "command": "npx",
      "args": ["-y", "minecraftkit", "mcp"]
    }
  }
}
```

Danh sách đầy đủ ở [trang công cụ MCP](tools.html).

## Cập nhật hoặc gỡ

```bash
npx minecraftkit@latest update --target claude
```

Muốn gỡ thì xoá `~/.claude/skills/minecraftkit` và các thư mục `mc-*` bên cạnh (Codex thì ở `~/.codex/skills`).

## Khi có trục trặc

**Trợ lý không dùng skill.** Mở lại trợ lý rồi chạy `npx minecraftkit doctor`. Gọi thẳng tên skill trong yêu cầu thì lúc nào cũng được.

**Báo thiếu Python.** Chỉ công cụ MCP và các script mới cần. Cài Python 3.10 trở lên; làm model và map thì chạy thêm `pip install numpy pillow`.

**Kết quả sai phiên bản.** Ghi rõ phiên bản trong yêu cầu, ví dụ 1.21.11. Định dạng vật phẩm, dialog và shader thay đổi ngay cả giữa các bản nhỏ.

Lỗi khác thì báo trên [GitHub](https://github.com/SalyyS1/minecraftkit/issues).
