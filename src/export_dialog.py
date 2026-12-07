from PySide6 import QtWidgets as W

CAPTURE_FORMATS=[
    ('laproj','Phiên làm việc','Mẫu, con trỏ, mốc và cấu hình'),
    ('bin','Dữ liệu nhị phân','16.384 từ 16 bit, little-endian'),
    ('csv','Bảng mẫu','Thời gian và mức logic của 16 kênh'),
    ('vcd','Dạng sóng VCD','Mở bằng trình xem tín hiệu số'),
    ('png','Ảnh đồ thị','Khung đang xem cùng con trỏ và mốc')]
EVENT_FORMATS=[
    ('csv','Bảng giải mã','Các sự kiện, ASCII và trạng thái, phân cách bằng dấu phẩy'),
    ('txt','Văn bản','Các cột phân cách bằng tab')]


def destination(parent,title,formats):
    dialog=W.QDialog(parent)
    dialog.setWindowTitle(title)
    layout=W.QVBoxLayout(dialog)
    layout.addWidget(W.QLabel('Chọn định dạng cần lưu'))
    options=W.QListWidget()
    for ext,name,description in formats:
        options.addItem(f'{name}  (.{ext})\n{description}')
    options.setCurrentRow(0)
    options.itemDoubleClicked.connect(dialog.accept)
    layout.addWidget(options)
    buttons=W.QDialogButtonBox(W.QDialogButtonBox.Cancel)
    buttons.button(W.QDialogButtonBox.Cancel).setText('Hủy')
    buttons.addButton('Chọn nơi lưu…',W.QDialogButtonBox.AcceptRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.resize(490,90+55*len(formats))
    if not dialog.exec():return None,None
    ext,name,_=formats[options.currentRow()]
    file=W.QFileDialog(parent,title)
    file.setAcceptMode(W.QFileDialog.AcceptSave)
    file.setDefaultSuffix(ext)
    file.setNameFilter(f'{name} (*.{ext})')
    file.selectFile('TangScope.'+ext)
    if not file.exec():return None,None
    path=file.selectedFiles()[0]
    if not path.lower().endswith('.'+ext):
        W.QMessageBox.information(parent,title,'Tên tệp cần có phần mở rộng .'+ext)
        return None,None
    return path,ext
