# RBXKit

[English](README.md)

<!-- ẢNH 1 (ngang, khoảng 1600 x 900): một game hoàn chỉnh của bộ kit, chụp ngay trong game. Không logo, không nhân vật cổ điển. -->

RBXKit giúp trợ lý AI làm game Roblox cùng với bạn. Bạn cứ nói theo ý mình; trợ lý dựng thế giới, viết code, làm giao diện và âm thanh. Trợ lý cho người chơi thử vào chơi và cho bạn xem ảnh, rồi mới nói là xong.

## Bắt đầu

Bạn cần [Node](https://nodejs.org) (chọn bản có chữ LTS) và một trợ lý AI, xem bên dưới.

**Windows:** nhấn phím Windows, gõ `cmd`, nhấn Enter. Rồi gõ dòng này và nhấn Enter:

```bash
npx -y https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz
```

(Trong cửa sổ PowerShell màu xanh, dòng này hay báo chữ đỏ về script. Cửa sổ `cmd` màu đen thì không bị.)

**macOS và Linux:** mở chương trình Terminal rồi gõ đúng dòng đó, không thêm `sudo`.

Nó tự tìm trợ lý của bạn, nói rõ sẽ ghi vào thư mục nào và hỏi một lần. Sau đó mở trợ lý và nói, ví dụ:

```text
Dùng RBXKit làm cho mình một game câu cá thư giãn trên Roblox. Cho mình xem ảnh trước nhé.
```

Từ đây bạn chỉ cần nói: "cho xem đi", "tối hơn chút", "quay lại như cũ", "thêm shop", "cho mình chơi thử". Trợ lý tự chạy mọi lệnh. Bạn nói tiếng Việt, có dấu hay không dấu đều được; game thì mặc định dùng tiếng Anh, vì làm cho người chơi nước ngoài.

## Bạn nhận được gì

- **Có game ngay ngày đầu.** Bạn không bắt đầu từ một mặt đất trống. Bản đầu tiên chơi được luôn, rồi sửa dần từng bước: chủ đề, bản đồ, luật chơi.
- **Sáu phong cách**, mỗi phong cách gồm cả thế giới lẫn giao diện: thế giới đồ chơi rực rỡ, hòn đảo ấm áp, ngôi làng cổ tích, rừng tối với đèn lồng, thành phố neon sau mưa, trạm vũ trụ sạch sẽ.
- **Các phần làm sẵn, ăn khớp với nhau:** lưu dữ liệu, chia vòng đấu, shop, trao đổi, quà mỗi ngày, nhiệm vụ, âm thanh, hiệu ứng, menu vừa màn hình điện thoại.
- **Luôn kiểm tra trước khi nói "xong".** Tên viết sai, tin nhắn không an toàn giữa người chơi và máy chủ, chữ bị tràn, chỗ không ai tới được.
- **Người chơi thử.** Người mới có đồng hồ bấm giờ, kẻ gian lận, ba mươi người cùng lúc. Họ đã làm gì, bạn đọc được bằng câu chữ bình thường.
- **Mọi tệp đều là của bạn.** Game nằm trong thư mục riêng trên máy bạn, không có bộ kit vẫn chạy.

<!-- GAME MẪU: bảng gồm ảnh, tên, một câu giới thiệu và câu để nói với trợ lý. Có ở phiên bản sau. -->

<!-- ẢNH 2: cùng một góc bản đồ trong cả sáu phong cách, xếp thành một hàng. -->

## Cần những gì

| | Không có Roblox Studio | Có Roblox Studio |
|---|---|---|
| Máy tính | Windows, macOS hoặc Linux | Windows 10 trở lên, macOS 10.14 trở lên ([trang chính thức](https://create.roblox.com/docs/studio/setup)) |
| Tài khoản Roblox | chưa cần khi bắt đầu | cần, miễn phí |
| Làm được | lên ý tưởng, dựng game, kiểm tra, cho người chơi thử vào chơi, xem ảnh | tất cả những việc đó, và tự mình đi trong game thật |
| Chưa làm được | cảm nhận game, phát hành | |

Khi làm game đầu tiên, máy bạn có thêm bốn chương trình nhỏ miễn phí (khoảng 20 MB) trong thư mục `.rbxkit`. Người chơi thử cần thêm một chương trình nữa là r-engine, do người khác làm; trợ lý sẽ hỏi bạn trước. Tất cả đều tải từ trang chính thức của từng chương trình và được so mã kiểm tra. Không có gì được cài vào hệ thống.

## Tốn bao nhiêu

RBXKit miễn phí. Trợ lý AI thì có thể mất tiền, và gói bạn dùng quyết định một ngày làm được bao nhiêu. Giá xem ngày 23 tháng 12 năm 2026:

| Trợ lý | Miễn phí | Trả tiền |
|---|---|---|
| [Claude Code](https://claude.com/pricing) | không | từ 20 đô một tháng (17 đô nếu trả theo năm) |
| [Codex](https://learn.chatgpt.com/docs/pricing) | có, cho việc nhỏ | từ 8 đô một tháng |
| [Antigravity](https://antigravity.google/pricing) | có, giới hạn theo tuần | dùng được nhiều hơn |

Cursor, GitHub Copilot, Windsurf, OpenCode, Gemini CLI, Kiro và các trợ lý khác đọc được skill cũng dùng được. Làm trọn một game là việc dài: với gói miễn phí sẽ mất nhiều ngày. Roblox Studio và tài khoản Roblox đều miễn phí. Muốn phát hành thì phải theo điều kiện riêng của Roblox.

## Những gì nó không làm

- Không phát hành gì khi bạn chưa đồng ý rõ ràng, và không bao giờ hỏi mật khẩu hay cookie đăng nhập.
- Không tiêu Robux, không mua người chơi, lượt thích hay lượt ghé.
- Không sao chép game, tên, nhạc hay model của người khác.
- Không hứa game sẽ nổi. Người ta có thích hay không, chỉ khi có người chơi mới biết.

## Nói thật về giới hạn

- Phiên bản 1 còn mới. Chưa có game nào làm bằng bộ kit được phát hành cho công chúng.
- Không có Studio thì bạn chỉ xem được ảnh vẽ lại, không phải ánh sáng thật của Roblox. Cảm giác chơi, độ mượt trên điện thoại, âm thanh và việc mua bằng Robux thật chỉ thử được trong chính Roblox. Lần nào trợ lý cũng nói rõ phần nào chưa được thử.
- Người chơi thử tìm ra chỗ hỏng hoặc khó hiểu. Họ không biết thế nào là vui. Việc đó cần bạn bè của bạn.
- [Roblox quyết định](https://create.roblox.com/docs/en-us/production/publishing/publish-games-and-places) ai được mở game cho ai: phải xác minh tuổi, còn với người chơi dưới 16 tuổi thì cần nhiều hơn thế. Trợ lý cho bạn biết quy định của ngày hôm đó, nhưng bấm và trả lời là việc của bạn.
- Trong năm 2026 có nhiều người ở Việt Nam [báo trên diễn đàn Roblox](https://devforum.roblox.com/t/4731579) rằng trang web Roblox không mở được, hoặc game không hiện cho người chơi trong nước. Trợ lý hỏi bạn chuyện này trước khi bắt đầu.
- Trợ lý cũng có lúc sai, như con người. Hãy tự xem game trước khi cho người khác xem.

## Về sau

Muốn lên bản mới nhất: gõ lại dòng lệnh trên [trang hướng dẫn cài](https://salyys1.github.io/minecraftkit/roblox/vi/install/). Thêm một chữ phía sau thì cũng dòng đó cho biết kit đang nằm ở đâu và bạn đã sửa gì (`list`), hoặc gỡ kit ra (`uninstall`: chỉ gỡ tệp của chính nó, game của bạn vẫn còn):

```bash
npx -y https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz list
npx -y https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz uninstall
```

Những gì bạn sửa trong các tệp của bộ kit đều được giữ. Bộ kit không thu thập và không gửi dữ liệu nào về bạn.

Với trợ lý không chạy được lệnh, ví dụ Claude Desktop, có một máy chủ theo chuẩn Model Context Protocol. Nó chỉ làm việc trong thư mục bạn chỉ định:

```json
{ "mcpServers": { "rbxkit": { "command": "npx", "args": ["-y", "https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz", "mcp", "--folder", "C:\\Users\\An\\Documents\\Games"] } } }
```

## Giấy phép

Được dùng, sửa và chia sẻ miễn phí, kể cả trong game có kiếm tiền, chỉ cần ghi nguồn "RBXKit by SalyVn / Salyyy".
Không được bán các tệp của bộ kit, dù đã sửa hay chưa, dù bán lẻ hay nằm trong một sản phẩm trả tiền.

Văn bản pháp lý: [LICENSE](LICENSE) cho mã nguồn, [LICENSE-ASSETS](LICENSE-ASSETS) cho thế giới, hình ảnh và bài viết, [CREDITS.md](CREDITS.md) cho phần của người khác, [NOTICE.md](NOTICE.md).

RBXKit là dự án độc lập, không liên kết với Roblox Corporation. Luau là nhãn hiệu của Roblox Corporation.
