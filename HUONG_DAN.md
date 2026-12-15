# TangScope 0.3 • Sipeed Tang Nano 9K

## Kết nối với RTL đã cung cấp

1. Giải nén toàn bộ gói Windows x64. Chạy **TangScope.exe** trong thư mục ngoài cùng. Gói portable có Python 3.12 và các thư viện đi kèm. Để chạy từ mã nguồn, dùng Python 3.12 rồi chạy `python -m pip install -r requirements.txt` và `python app.py`. Có thể tạo EXE một tệp bằng build_windows.cmd trên Windows.
2. Chọn **RTL · COBS**, quét và chọn đúng cổng COM của bo. App dùng **921.600 baud, 8N1** theo uart_tx.v và uart_rx.v. Với bitstream thu bình thường, la_top có UART_DIAGNOSTIC=0. Bitstream chẩn đoán chỉ gửi chuỗi kiểm tra UART.
3. Bấm **Kết nối**. App gửi STATUS. Khi thấy IDLE, chọn **Cạnh lên**, **Cạnh xuống** hoặc **Pattern**. Nhập Npre trong khoảng 0–16.383. Mặc định 4.096 mẫu, tương ứng 40,96 µs trước trigger ở 100 MSa/s. Với Pattern, bit mask bằng 1 tham gia so khớp. Ví dụ mask 000F và giá trị 0005 yêu cầu CH3…CH0 = 0101.
4. Chọn **Thu bản ghi**. App gửi CONFIG và ARM, đợi FPGA tự truyền META và 256 gói DATA. Khi chưa thấy trigger, kiểm tra kênh, cạnh và mask. App đợi META tối đa 30 giây. Tùy chọn **Lặp thu** chỉ bắt đầu lượt mới sau khi hoàn tất lượt trước.
5. **Hủy thu** khi đang chờ sẽ gửi CANCEL. Trong POST hoặc SEND, FPGA hoàn tất bản ghi và app đọc bỏ phần còn lại. **Trạng thái** kiểm tra bo khi rảnh. **Hủy trên bo** dùng khi kết nối lại với một lần thu cũ đang ở FILL hoặc WAIT_TRIG. Nếu thấy FAULT, kiểm tra reset/clock của bo. Nhật ký lưu các lỗi BUSY, BAD_CFG, BAD_FRAME, BAD_CMD và BAD_STATE.
6. **Nền sáng / Nền tối** ở thanh trên cùng áp dụng cho cả vùng sóng, trục, con trỏ, mốc và bảng. App ghi nhớ lựa chọn trên máy. Màu kênh gốc được giữ trong phiên làm việc.

### Dùng thử

Khi mở app, bản ghi mẫu 100 MSa/s cho phép xem UART CH2 ở 460.800 baud, 8N1, giải mã thành TANG. Đây là baud của tín hiệu đo. Cổng UART giao tiếp FPGA dùng 921.600 baud. SPI dùng CH3/4/5/6 theo thứ tự SCLK/MOSI/MISO/CS, mode 0. I²C dùng SDA/SCL ở CH7/8. PWM ở CH0 có chu kỳ 2,7 µs, duty 33,33%. Chọn Thiết bị mô phỏng để thử luồng lệnh COBS.

Mở **RTL-counter-100M.laproj** để xem dữ liệu lấy từ mô phỏng chân UART của la_top với bộ đếm 16 bit. Trigger cạnh lên CH0 tại mẫu 4.096. A và B cách nhau hai mẫu, Δt = 20 ns. CH0 có tần số 50 MHz và duty 50%. Đây là kích thích số lý tưởng trong mô phỏng; băng thông đầu dò thực tế cần đo riêng.

### Tương thích và thang thời gian

- Chọn **0.2 · LA9K** nếu sử dụng firmware đời trước, có lệnh Thu ngay và lựa chọn baud. Chế độ **RTL · COBS** chỉ cung cấp ba kiểu trigger mà command_ctrl.v hỗ trợ.
- Khi mở LA Project, tốc độ mẫu và vị trí trigger lấy từ bản ghi. Tệp 0.1/0.2 vẫn dùng 27 MSa/s. BIN thuần chỉ có 32.768 byte dữ liệu nên app hỏi tần số khi mở. Chọn 27.000.000 Hz cho bản ghi cũ và 100.000.000 Hz cho cấu hình RTL mặc định.
- META xác định tốc độ mẫu. Trong la_top.v, SAMPLE_RATE_HZ mặc định bằng 100.000.000 và ghi đè tham số mặc định của packet_tx. Tại tốc độ này, mỗi bước là 10 ns, toàn cửa sổ là 163,84 µs, timestamp cuối là 163,83 µs. Thời điểm của mẫu i tính bằng i/Fs. Số mẫu sau trigger bằng 16.383 − Npre. App áp dụng Fs cho đồ thị, con trỏ, mốc, phép đo, UART/PWM, CSV và VCD.
- Bản ghi giữ 16.384 từ 16 bit little-endian, CH0 ở bit thấp nhất. Dữ liệu được FPGA đọc ra theo thứ tự thời gian từ bộ đệm vòng. Tổng payload là 32 KiB.

## Đặc tả truyền thông

Các số nhiều byte theo thứ tự little-endian. Tính CRC32/ISO-HDLC trên thân gói, nối CRC 4 byte, mã hóa COBS toàn bộ rồi thêm byte 00. Chỉ cho phép một lệnh đang chờ phản hồi vì REPLY không chứa opcode.

| Loại | Nội dung thân gói trước CRC |
|---|---|
| CONFIG 01 | 01, mode u8, channel u8, pattern u16, mask u16, Npre u16. Mode 0 cạnh lên, 1 cạnh xuống, 2 pattern. |
| ARM 02, CANCEL 03, STATUS 04 | Một byte opcode |
| REPLY 81 | 81, mã kết quả u8, trạng thái trước lúc thực thi u8 |
| META 82 | 82, session ID u16, số mẫu u16, tần số Hz u32, số kênh u8, chỉ số trigger u16 |
| DATA 83 | 83, session ID u16, số thứ tự u8, cờ cuối u8, 64 từ mẫu u16 |

Trạng thái 0…5 lần lượt là IDLE, FILL, WAIT_TRIG, POST, SEND, FAULT. Mã kết quả 0…5 lần lượt là OK, BUSY, BAD_CFG, BAD_FRAME, BAD_CMD, BAD_STATE. Ứng dụng kiểm tra CRC từng khung, thông tin META, session ID, thứ tự 0…255, số byte và cờ cuối duy nhất ở gói 255. Khung lỗi bị loại trước khi cập nhật đồ thị. Nếu một lượt lỗi, ứng dụng đồng bộ lại bằng STATUS ở lần thu sau.

META chiếm 18 byte, mỗi DATA chiếm 139 byte kể cả CRC, COBS và 00, tổng cộng 35.602 byte. Khoảng nghỉ TX_BYTE_GAP_US mặc định 20 µs giữa các byte cùng baud 921.600 làm thời gian truyền gần 1,10 giây. Cửa sổ lấy mẫu và thời gian truyền là hai khoảng riêng.

## Quan sát và phân tích

- **Chọn kênh:** chọn **Xóa tất cả**, rồi bật một kênh để xem riêng. **Chọn tất cả** đưa đủ 16 kênh trở lại.
- **Đặt con trỏ:** nhập thời gian (µs) vào ô A hoặc B rồi nhấn Enter. Giá trị được làm tròn đến mẫu gần nhất theo tốc độ mẫu của bản ghi. Phím ↑/↓ dịch một mẫu. Kéo đường A/B hoặc nhấp chuột phải lên vùng sóng và chọn **Đặt A/B tại đây**. Khi con trỏ ngoài khung, dùng **Tới A**, **Tới B** hoặc **Xem A–B**. Hai ô thời gian và Δt cập nhật ngay cả khi đường con trỏ nằm ngoài khung.
- **Dịch vùng xem:** sau khi zoom, kéo thanh trượt dưới trục thời gian. Độ rộng cửa sổ và vị trí tuyệt đối của A/B được giữ nguyên.
- **Mốc:** nhấp phải trên sóng → **Thêm mốc tại đây…**. Trong tab **Mốc thời gian**, chọn một mốc để tìm, đổi tên, gán A/B hoặc xóa riêng. Ctrl + nhấp chọn hai mốc → **Đo giữa hai mốc** để gán A/B theo thứ tự thời gian, zoom vào khoảng chọn và đọc số mẫu, Δt. Mốc thuộc bản ghi hiện tại; lưu LA Project nếu cần mở lại.
- **Xuất:** chọn **Lưu / xuất** để thấy đồng thời năm định dạng với mô tả. Chọn định dạng trước rồi chọn nơi lưu. Nút **Xuất kết quả** trong tab Giải mã dùng cùng cách chọn cho CSV/TXT.
- **Giải mã:** cột ASCII đứng cạnh cột Hex/sự kiện. UART và dữ liệu I²C hiển thị ký tự; SPI hiển thị cả MOSI/MISO. Ký tự điều khiển dùng tên như `<LF>`, `<CR>`; byte ngoài ASCII và sự kiện không có byte dùng “—”. Cột trạng thái phân biệt OK, ERROR (parity/stop), INCOMPLETE, ACK, NACK và INFO. Hai cột này được giữ khi xuất CSV/TXT.

- Để đo tần số, chu kỳ, duty cycle, độ rộng cao/thấp và glitch, chọn tab **Phép đo**. Trễ tính từ cạnh lên đầu tiên trên kênh chuẩn đến cạnh lên đồng thời hoặc tiếp theo trên kênh đo. Vùng tô dày biểu thị nhiều chuyển mức trong một pixel. Phóng to để xem cạnh riêng. Các phép đo luôn dùng mẫu gốc.
- Nhấp phải tên kênh để đặt tên và màu. Menu **Phân tích** hỗ trợ tìm giá trị bus, chuyển đơn vị trục và đi tới trigger. Trong bảng giải mã, nhấp đúp để xem vùng tín hiệu tương ứng.

## Kiểm thử từ mã nguồn

- `python checks.py` chạy kiểm tra tương thích LA9K và benchmark 100 lượt COBS. Cài thêm psutil để đo RSS. `python interaction_checks.py` và `python rtl_tests.py` kiểm tra thao tác giao diện, giao thức mới và chuyển thang thời gian.
- `python -m pip install psutil` rồi `python stability.py 60` chạy thử bền 60 phút với thiết bị mô phỏng. `python uart_check.py` kiểm tra LA9K qua PTY trên Linux.
- `python rtl_check.py DUONG_DAN_RTL` dùng Icarus Verilog kiểm tra ba kiểu trigger. `python verification/wire_check.py DUONG_DAN_RTL uart.bin` dùng Verilator, make và trình biên dịch C++ để chạy toàn bộ các bit RX/TX, thay PLL bằng clock lý tưởng 100 MHz. DUONG_DAN_RTL là thư mục chứa các tệp .v đã cung cấp. `python serial_replay.py uart.bin` trên Linux phát lại dữ liệu qua PTY vào GUI.
- Kết quả đo và phạm vi kiểm chứng nằm trong ket_qua_kiem_thu.txt. Gói Windows cần được kiểm tra trên máy Windows x64 có COM của bo.
