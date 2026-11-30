from PyQt6.QtWidgets import QApplication, QMainWindow
import interface

class MyForm(QMainWindow, interface.UI_MainWindow):
    def __init__(self):
        super().__init__()
        self.setupUi(self)
app = QApplication([])
window = MyForm()
window.show()
app.exec()
