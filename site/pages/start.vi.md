# Bắt đầu

Bạn cần [Claude Code](https://claude.com/claude-code) hoặc Codex, và [Node.js](https://nodejs.org) 18 trở lên. Kit miễn phí.

## 1. Cài một lần

Mở cửa sổ lệnh và chạy đúng một dòng. Trên Windows hãy dùng Command Prompt: bấm Start, gõ `cmd`, nhấn Enter.

```bash
npx minecraftkit
```

Nó tự tìm trợ lý trên máy, cài kit, xem máy còn thiếu gì và hỏi bạn một lần trước khi tải. Đó là dòng lệnh cuối cùng bạn phải gõ.

## 2. Nói điều bạn muốn

Mở trợ lý và dán câu này, hoặc tự viết câu của bạn:

```text
Dùng MCKit làm cho mình khu spawn đền cổ trong rừng cho server Minecraft. Cho mình xem ảnh trước nhé.
```

Trong Claude Code, bạn cũng có thể bắt đầu bằng `/mc`. Viết sai chính tả hay không dấu đều được: "hoi an pho co den long" hay "miền tây sông nước chợ nổi" nó đều hiểu. Chỗ nào bạn không nói, trợ lý tự quyết rồi báo lại.

![Chín hòn đảo: phố đèn lồng, tông môn tu tiên, vịnh viking, thị trấn cao bồi, đảo kẹo, làng nấm, thiên đường, bệnh viện bỏ hoang, chợ Giáng sinh](media/start/themes.webp)

Chín bản đầu tiên, mỗi bản dựng từ một câu: phố đèn lồng, tông môn tu tiên, vịnh viking, miền viễn tây, đảo kẹo, làng nấm, thiên đường, bệnh viện bỏ hoang, chợ Giáng sinh. Từ đó bạn sửa tiếp bằng lời.

![Phố đèn lồng nhìn từ mắt người chơi trong Minecraft](media/start/lantern-town.webp)

Còn đây là lúc vào game, ngay sau câu "hội an phố cổ đèn lồng có nhiệm vụ". Chưa chỉnh gì thêm.

## 3. Cứ thế nói tiếp

| Bạn nói | Bạn nhận được |
|---|---|
| "cho xem đi" | ảnh của mọi thứ: map, vũ khí, menu, hiệu ứng |
| "tối hơn chút", "tháp to lên" | bản mới, chỉ làm lại phần vừa đổi |
| "quay lại như cũ" | bản ngay trước đó |
| "thêm shop", "thêm boss" | phần mới, cùng phong cách |
| "cho vào chơi thử" | server thử trên máy bạn, vào `localhost` trong Minecraft |
| "đưa lên server của mình" | file, hướng dẫn cài và hỗ trợ tải lên |
| "lag quá", "bị lỗi rồi" | dán log hoặc tả thứ bạn thấy, trợ lý đi tìm nguyên nhân |

Lần đầu vào chơi thử, trợ lý sẽ hỏi bạn có đồng ý với [EULA của Minecraft](https://www.minecraft.net/eula) không. Trước khi thay đổi một server thật, nó cũng hỏi lại.

## Phía sau những câu nói đó

1. **Lên kế hoạch.** Hỏi nhiều nhất một lượt, và chỉ hỏi điều làm thay đổi kết quả.
2. **Dựng.** Map, resource pack, dialog, hiệu ứng và plugin cùng nằm trong một dự án, chung một chủ đề.
3. **Ngắm.** Trợ lý soi ảnh, chọn chỗ yếu nhất và sửa, khoảng ba lượt.
4. **Chơi thử.** Server chạy ngay trên máy, cài sẵn mọi thứ.
5. **Bàn giao.** Một thư mục gồm file, các bước cài và danh sách những gì chưa thử.

Tất cả nằm trong một thư mục bình thường trên máy bạn. Mở ra xem, sửa hay xóa đều được.

## Nên biết

- Ví dụ và phần có sẵn làm cho Minecraft Java **1.21.11**. Server bạn chạy bản khác thì nói với trợ lý.
- Người chơi không cần cài mod. Ai từ chối resource pack vẫn có menu và HUD dạng đơn giản.
- Dùng trên server có kiếm tiền cũng được. [Hai điều kiện](https://github.com/SalyyS1/minecraftkit#license): ghi nguồn và không bán lại file.

## Khi gặp trục trặc

**Trợ lý không biết MCKit là gì.** Đóng rồi mở lại, và viết "Dùng MCKit" trong câu của bạn.

**Báo "running scripts is disabled on this system".** Đó là PowerShell trên máy Windows mới. Hãy dùng Command Prompt (bấm Start, gõ `cmd`), hoặc gõ `npx.cmd minecraftkit`.

**Cài đang dở thì dừng.** Chạy lại `npx minecraftkit`, nó sẽ làm tiếp phần còn thiếu.

**Chuyện khác.** Chép thông báo lỗi vào cho trợ lý trước. Vẫn chưa được thì báo trên [GitHub](https://github.com/SalyyS1/minecraftkit/issues).

## Dành cho dev

Mỗi bước cũng là một lệnh: `npx minecraftkit new`, `build`, `look`, `check`, `try`, `undo`, `ship`. File và tùy chọn có trong [hướng dẫn dự án](https://github.com/SalyyS1/minecraftkit/blob/main/references/project-workflow.md), phần còn lại ở [trang công cụ](tools.html). Muốn cài mà không phải trả lời câu hỏi, dùng `npx minecraftkit install --target claude` hoặc `--target codex`.
