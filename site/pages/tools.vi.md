# Công cụ

Bạn không cần biết tên công cụ nào, cũng không phải bật gì. Cứ nói điều mình cần, ví dụ "server lag quá" hay "texture bị tím hết". Trợ lý tự tìm đúng công cụ trong kit và chạy. Trước khi thay đổi server hoặc file của bạn, nó sẽ nói rõ sắp làm gì và hỏi lại.

Danh sách bên dưới dành cho ai tò mò. Mô tả giữ nguyên tiếng Anh vì trợ lý đọc đúng nội dung này.

## Dành cho người rành kỹ thuật

Công cụ nào cũng luôn dùng được. MCP server chỉ liệt kê sẵn vài cái cho nhẹ phiên làm việc, phần còn lại gọi qua `mc_find_tool` và `mc_run_tool`. Việc gì làm thay đổi server, thế giới hoặc file có sẵn thì đi qua `mc_run_change`, và trợ lý sẽ hỏi bạn trước. Muốn liệt kê thêm thì khởi động bằng `npx minecraftkit mcp --tools core,hosting` hoặc `--tools all`, hoặc đặt biến `MINECRAFTKIT_TOOLS`.
