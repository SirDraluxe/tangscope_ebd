# TangScope 0.2 • Logic analyzer cho Tang Nano 9K

**Windows 64-bit:** giải nén toàn bộ gói portable vào thư mục có quyền đọc và chạy **TangScope.exe** ở cấp ngoài cùng. Python 3.12 và các thư viện đã đi kèm. Cổng COM của bo cần xuất hiện trong Device Manager. Nếu Windows báo thiếu thư viện MSVC, cài Microsoft Visual C++ Redistributable 2015–2022 x64.

**Chạy từ mã nguồn:** dùng Python 3.12, mở terminal ở thư mục có app.py, chạy `python -m pip install -r requirements.txt`, rồi `python app.py`. Tệp workbench.ui có thể mở bằng Qt Designer. Để tạo EXE một tệp bằng PyInstaller trên Windows, chạy build_windows.cmd. Gói portable dùng trình khởi chạy Windows riêng và runtime đặt cạnh mã nguồn.

## Thao tác mới trong 0.2

- **Chọn kênh:** chọn **Xóa tất cả**, rồi bật một kênh để xem riêng. **Chọn tất cả** đưa đủ 16 kênh trở lại.
- **Đặt con trỏ:** nhập thời gian (µs) vào ô A hoặc B rồi nhấn Enter. Giá trị được làm tròn đến mẫu gần nhất ở 27 MSa/s (37,037 ns). Phím ↑/↓ dịch một mẫu. Kéo đường A/B hoặc nhấp chuột phải lên vùng sóng và chọn **Đặt A/B tại đây**. Khi con trỏ ngoài khung, dùng **Tới A**, **Tới B** hoặc **Xem A–B**. Hai ô thời gian và Δt cập nhật ngay cả khi đường con trỏ nằm ngoài khung.
- **Dịch vùng xem:** sau khi zoom, kéo thanh trượt dưới trục thời gian. Độ rộng cửa sổ và vị trí tuyệt đối của A/B được giữ nguyên.
- **Mốc:** nhấp phải trên sóng → **Thêm mốc tại đây…**. Trong tab **Mốc thời gian**, chọn một mốc để tìm, đổi tên, gán A/B hoặc xóa riêng. Ctrl + nhấp chọn hai mốc → **Đo giữa hai mốc** để gán A/B theo thứ tự thời gian, zoom vào khoảng chọn và đọc số mẫu, Δt. Mốc thuộc bản ghi hiện tại; lưu LA Project nếu cần mở lại.
- **Xuất:** chọn **Lưu / xuất** để thấy đồng thời năm định dạng với mô tả. Chọn định dạng trước rồi chọn nơi lưu. Nút **Xuất kết quả** trong tab Giải mã dùng cùng cách chọn cho CSV/TXT.
- **Giải mã:** cột ASCII đứng cạnh cột Hex/sự kiện. UART và dữ liệu I²C hiển thị ký tự; SPI hiển thị cả MOSI/MISO. Ký tự điều khiển dùng tên như <LF>, <CR>; byte ngoài ASCII và sự kiện không có byte dùng “—”. Cột trạng thái phân biệt OK, ERROR (parity/stop), INCOMPLETE, ACK, NACK và INFO. Hai cột này được giữ khi xuất CSV/TXT.

Bản 0.2 mở trực tiếp dự án 0.1. Giao thức FPGA, cấu hình lấy mẫu và định dạng bản ghi tiếp tục dùng đặc tả v1 bên dưới.

## Thử ngay

Khi mở app, đồ thị hiển thị một **bản ghi mẫu mô phỏng**. Chọn **Thiết bị mô phỏng → Kết nối → Thu bản ghi** để thực hiện một lượt thu mới. Muốn thử cạnh lên, chọn CH0; vạch T nằm tại mẫu 270 (10 µs). Chọn **Lặp thu** để tự bắt đầu lượt tiếp theo sau mỗi bản ghi thành công. Bỏ chọn để dừng sau lượt hiện tại. Có thể hủy khi đang chờ trigger hoặc truyền dữ liệu. Để chuyển sang bo, ngắt kết nối, quét cổng, chọn COM và baud khớp firmware rồi kết nối lại.

| Chức năng | Thao tác và kết quả mẫu |
|---|---|
| Quan sát | Con lăn để zoom, kéo ngang để pan, “Toàn khung” để khôi phục. Bật/tắt từng kênh, nhấp phải ô kênh để đổi tên/màu. Chọn đơn vị ns, µs hoặc ms trong menu Phân tích. |
| Đo con trỏ | Kéo A, B. App hiển thị thời điểm tại mẫu gần nhất, Δt có dấu, 1/\|Δt\| và từ 16 bit tại A/B. Menu Phân tích hỗ trợ đánh dấu, tới trigger, tìm bus theo mask và xem bus ở hệ 16/2. Các bit giữ nguyên vị trí gốc trong từ 16 bit. |
| Đo xung | CH0 có chu kỳ 10 µs, cao 3,333 µs và duty 33,33%. Chọn kênh đo CH1, chuẩn CH0 để thấy trễ 1 µs (36°). Trễ tính từ cạnh lên đầu tiên của kênh chuẩn tới cạnh lên kế tiếp hoặc đồng thời của kênh đo. |
| Đo glitch | Đếm xung hoàn chỉnh có độ rộng nhỏ hơn ngưỡng, cả mức cao và thấp. Độ rộng min/max lấy trên các đoạn có đủ hai cạnh. Tần số, duty và độ rộng cao/thấp lấy từ chu kỳ hoàn chỉnh. Dấu “—” nghĩa là thiếu cạnh để tính. |
| Giải mã UART | Mặc định RX=CH2, 115200 8N1, kết quả 54 41 4E 47 hex (“TANG”). Có thể gán cả RX/TX, đổi baud, parity và 1/2 stop bit. App gắn cờ lỗi parity/stop hoặc khung thiếu. |
| Giải mã SPI | CH3/4/5/6 = SCLK/MOSI/MISO/CS. Mode 0, CS tích cực thấp, 8 bit MSB-first. Nhận MOSI 9F A5 và MISO 42 3C. Có thể chọn cả bốn mode. |
| Giải mã I²C | CH7/8 = SDA/SCL. Mẫu chứa START, địa chỉ 7-bit 0x50 ghi + ACK, dữ liệu 0x34 + ACK, STOP. Hỗ trợ repeated START và NACK. |
| Giải mã PWM | CH0 cho 100 kHz, duty 33,33%. Nhấp đúp một dòng sự kiện để đặt A/B và phóng to đúng vùng. |
| Lưu và mở | LA Project lưu frame có CRC cùng cấu hình, tên/màu kênh, mốc, bus, zoom, decoder và con trỏ. BIN thuần có đúng 32 KiB; khi mở lại áp dụng cấu hình phần cứng cố định, không có trigger ID/index từ bản thu. CSV lưu mẫu, giây và 16 bit. VCD dùng thang 1 ps. PNG lưu vùng đồ thị hiện tại. Có thể xuất bảng giải mã sang CSV hoặc TXT. |

## Cấu hình và giới hạn đo

Mỗi xung clock ghi đồng thời 16 bit CH15…CH0 trong một word. 16.384 word little-endian ở 27 MHz tạo 32 KiB dữ liệu. Trục thời gian lấy từ i/27.000.000, không suy từ thời gian nhận byte qua USB. Bước lấy mẫu 37,037 ns; cửa sổ 606,815 µs, timestamp cuối 606,778 µs. Sai số lượng tử của chênh lệch hai cạnh lý tưởng có độ lớn nhỏ hơn một chu kỳ lấy mẫu. Độ trễ đầu vào, sai số clock và metastability cần đánh giá trên mạch. Xung ngắn giữa hai lần lấy mẫu có thể bị bỏ qua.

Thu và truyền nối tiếp là hai giai đoạn riêng. Tốc độ ghi nội bộ 54 MB/s; bản ghi dùng 16/26 khối BSRAM theo thiết kế của dự án. USB–UART chỉ cần truyền bản ghi sau khi thu. Chức năng pre-trigger vật lý tùy firmware; app đặt vạch T theo index FPGA trả về.

## Giao thức để ghép RTL

Các trường nhiều byte là **little-endian**, kết nối UART **8N1**. Mỗi gói: magic ASCII **LA9K** (4 byte), header 24 byte, payload, CRC32/ISO-HDLC (4 byte little-endian, tương đương zlib.crc32 trên header + payload). CFG và ACK dưới đây là quy ước tích hợp v1. Firmware gửi magic rồi 32 KiB thô, hoặc dùng giao thức CRC16, cần điều chỉnh trước khi ghép.

| Offset từ đầu frame | Trường |
|---|---|
| 0–3 | LA9K |
| 4–7 | version=1, type, channel count, flags=0; mỗi trường 1 byte |
| 8–11 | Capture ID. FPGA lặp lại ID trong mọi phản hồi |
| 12–15 | Sample rate |
| 16–19 | Sample count |
| 20–23 | Trigger index; FFFFFFFF nếu chưa xác định |
| 24–27 | Số byte payload |
| 28… | Payload, tiếp theo CRC32 |

Với CAPTURE_DATA (82 hex), channels=16, rate=27000000, count=16384, payload=32768, tổng frame=32800. Word thứ i là mẫu i, bit j là CHj. Với lệnh và ACK, channels/rate/count bằng 0; trigger index là FFFFFFFF. Mọi ID và thông số ở header là uint32 ngoại trừ bốn trường 1 byte. Capture ID do PC tạo theo phiên kết nối.

| Lệnh hex | Payload yêu cầu | Phản hồi |
|---|---|---|
| 01 PING | Rỗng | ACK |
| 02 GET_INFO | Rỗng | ACK + chuỗi UTF-8 nhận diện |
| 03 SET_CONFIG | mode:u8, channel:u8, mask:u16, value:u16 | ACK. Mode 0 thu ngay, 1 cạnh lên, 2 cạnh xuống, 3 pattern. Pattern khớp khi (word AND mask) = (value AND mask). |
| 04 ARM | Rỗng | ACK, bắt đầu chờ trigger |
| 05 ABORT | Rỗng | ACK, trở về idle |
| 06 GET_STATUS | Rỗng | ACK + 1 byte trạng thái: 00 idle, 01 chờ/đang thu, 02 sẵn sàng |
| 07 READ_CAPTURE | Rỗng | Một frame CAPTURE_DATA |
| 80 ACK | Byte đầu là opcode được xác nhận, tiếp theo là dữ liệu nếu có | FPGA → PC |
| 81 ERROR | Chuỗi UTF-8 mô tả lỗi | FPGA → PC |

App bắt tay PING/GET_INFO, cấu hình, ARM, thăm dò STATUS rồi READ_CAPTURE trong QThread. Bộ phân tích ghép các phần đọc ngắn, tìm magic sau byte rác, kiểm tra version, flags, độ dài, kích thước mẫu, ID và CRC trước khi thay bản ghi đang xem. Timeout chờ trigger 30 s, timeout truyền phụ thuộc baud. Capture lỗi được loại và app thử ABORT. Người dùng có thể thu lại. Mô phỏng đi qua cùng codec và cùng chuỗi lệnh.

## Kiểm thử và nghiệm thu

Chạy `python interaction_checks.py` để kiểm tra giao diện 0.2 (con trỏ, chuột phải, hai mốc, ASCII và xuất tệp). Chạy `python checks.py` để kiểm tra codec, capture, mất byte, CRC, trigger, hủy, counter 0…16383, decoder, xuất/nhập và benchmark GUI. Để đo RAM cài thêm psutil. Chạy `python checks.py --minutes 60` để thử bền GUI và bộ mô phỏng. Trên Linux/macOS, `python uart_check.py` kiểm tra pySerial qua cặp cổng ảo với nhịp truyền mô phỏng 460.800 baud. Kết quả thực nghiệm của bản phát hành nằm trong ket_qua_kiem_thu.txt.

| Tiêu chí | Cách đối chiếu trên PC mục tiêu |
|---|---|
| Parse <100 ms; hiển thị <200 ms; zoom/pan <50 ms | So thời gian parse, display, zoom và pan trong benchmark. Kiểm lại ở độ phân giải sử dụng, cả trên tín hiệu có mật độ cạnh cao. |
| Cập nhật <1,5 s ở 460.800 baud, bỏ thời gian chờ trigger | Với bo phát counter, đo từ khi sẵn sàng truyền tới khi đồ thị cập nhật. Riêng thời gian lý tưởng truyền 32.800 byte UART 8N1 là 0,712 s. |
| ≥100 lượt liên tiếp; ≥60 phút; RAM <300 MB | Kiểm số capture ID, số lỗi và RSS. Lặp lại thử bền trên Windows với bo thật. |
| Toàn vẹn 16 kênh × 16.384 mẫu | Phát D[n]=n; so sánh toàn bộ word với n. Ngoài counter, dùng walking-one trên 16 bit để kiểm thứ tự dây và hai bit cao. |
| Windows độc lập Python | Giải nén và chạy EXE trên Windows x64 sạch, mở mẫu, thu qua COM, lưu rồi mở lại LA Project. |

Bản dựng đã được kiểm thử trên Linux với Qt offscreen, mô phỏng thiết bị và cổng nối tiếp ảo. Chưa nghiệm thu trên Windows vật lý, với bo thực hoặc theo thời lượng 60 phút. CAN, I²S và 1-Wire là các hướng mở rộng của đề xuất.

Khi có nhiều cạnh trong một pixel, vùng tô trên kênh biểu thị cả mức 0 và 1 đã xuất hiện trong khoảng đó. Phóng to để xem các cạnh riêng lẻ. Phép đo và decoder luôn dùng toàn bộ mẫu gốc.
