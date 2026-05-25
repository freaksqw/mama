import sys, os, pymysql
from PyQt6.QtWidgets import *
from PyQt6.QtGui import QPixmap, QImage
from PyQt6.QtCore import Qt, pyqtSignal
from pu_ui.login import Ui_LoginWin
from pu_ui.main_win import Ui_MainWin
from pu_ui.product_form import Ui_ProductForm

CONFIG = {
    "theme": "Обувь",
    "app_title": "Магазин обуви",
    # Данные подключения к БД — меняй пароль если нужно
    "db_host": "localhost", "db_user": "root", "db_password": "GetMe911", "db_name": "universal_shop",
    # Названия таблиц для этой темы
    "product_table": "shoes", "categories_table": "shoe_categories", "suppliers_table": "shoe_suppliers",
    # Колонки таблицы товаров
    "product_columns": ["name", "description", "price", "unit", "quantity", "discount", "image_path"],
    # Внешние ключи
    "category_fk": "category_id", "supplier_fk": "supplier_id",
    # Поля которые показываются в карточке
    "display_fields": ["name", "category_name", "supplier_name", "price", "unit", "quantity", "discount"],
    # Подписи полей на русском
    "field_labels": {
        "name": "Название", "category_name": "Категория", "supplier_name": "Поставщик", "description": "Описание",
        "price": "Цена", "unit": "Ед.изм", "quantity": "Кол-во", "discount": "Скидка %", "image_path": "Фото"
    },
    # Какие поля используются для цены, скидки, количества и фото
    "price_field": "price", "discount_field": "discount", "quantity_field": "quantity", "image_field": "image_path",
    # По каким полям идёт поиск и фильтрация
    "search_fields": ["name", "description"], "filter_field": "supplier_name", "sort_field": "quantity",
    # Правила подсветки карточек — меняй цвета и условия если в задании другие
    "highlight_rules": [("discount > 15", "#2E8B57"), ("quantity == 0", "lightblue")]
}


def sql(q, p=(), one=False):
    # Каждый раз создаём новое соединение с БД и закрываем после запроса
    c = pymysql.connect(host=CONFIG["db_host"], user=CONFIG["db_user"],
                        password=CONFIG["db_password"], database=CONFIG["db_name"],
                        charset='utf8mb4')
    cur = c.cursor()
    cur.execute(q, p)
    # one=True — вернуть одну строку (fetchone), иначе все строки (fetchall)
    r = cur.fetchone() if one else cur.fetchall()
    c.commit()
    c.close()
    return r

def warn(w, t): QMessageBox.warning(w, 'Ошибка', t)
def err(w, t):  QMessageBox.critical(w, 'Ошибка БД', str(t))

class LoginWin(QWidget, Ui_LoginWin):
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.c.clicked.connect(self.login)
        # lambda нужна чтобы передать аргументы в слот — иначе clicked не примет их
        self.d.clicked.connect(lambda: self.go('Гость', 'guest'))

    def login(self):
        ln, pw = self.a.text().strip(), self.b.text()
        if not ln:
            warn(self, 'Введите логин')
            return
        try:
            # JOIN с таблицей roles чтобы получить название роли по role_id
            row = sql("SELECT full_name, r.name FROM users u JOIN roles r ON u.role_id=r.id WHERE login=%s AND password=%s",
                      (ln, pw), one=True)
        except Exception as e:
            err(self, e)
            return
        # row будет None если пользователь не найден — тогда показываем ошибку
        if row:
            self.go(*row)
        else:
            warn(self, 'Неверный логин или пароль')

    def go(self, name, role):
        # Окно входа не закрываем (close), а скрываем (hide) — чтобы вернуться при выходе
        self.mw = MainWin(name, role, self)
        self.mw.show()
        self.hide()

class Card(QFrame):
    def __init__(self, data, role, on_edit, on_del):
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        pid = data["id"]
        lay = QHBoxLayout(self)

        # Фото товара
        lbl = QLabel()
        lbl.setFixedSize(80, 55)
        lbl.setScaledContents(True)
        img_path = data.get(CONFIG["image_field"])
        # Если картинки нет или файл не существует — показываем заглушку
        src = img_path if img_path and os.path.exists(img_path) else 'images/picture.png'
        if not os.path.exists('images/picture.png'):
            os.makedirs('images', exist_ok=True)
            img = QImage(80, 55, QImage.Format.Format_RGB32)
            img.fill(Qt.GlobalColor.lightGray)
            img.save('images/picture.png')
        lbl.setPixmap(QPixmap(src))
        lay.addWidget(lbl)

        # Информация о товаре
        info = QVBoxLayout()
        for f in CONFIG["display_fields"]:
            if f not in data or data[f] is None:
                continue
            label = CONFIG["field_labels"].get(f, f)
            val = data[f]
            # Обработка цены со скидкой — зачёркнутая цена через HTML-тег <s>
            if f == CONFIG["price_field"] and CONFIG["discount_field"] and data.get(CONFIG["discount_field"], 0):
                disc = float(data[CONFIG["discount_field"]])
                if disc > 0:
                    final_price = float(val) * (100 - disc) / 100
                    info.addWidget(QLabel(
                        f'{label}: <s style="color:red">{float(val):.2f} руб.</s> {final_price:.2f} руб. (скидка {disc:.0f}%)'
                    ))
                    continue
            info.addWidget(QLabel(f'{label}: {val}'))
        lay.addLayout(info)
        lay.addStretch()

        # Подсветка карточки в зависимости от правил из CONFIG
        qty = int(data.get(CONFIG["quantity_field"], 0)) if CONFIG["quantity_field"] else 0
        disc = float(data.get(CONFIG["discount_field"], 0)) if CONFIG["discount_field"] else 0
        price = float(data.get(CONFIG["price_field"], 0)) if CONFIG["price_field"] else 0
        for cond, color in CONFIG["highlight_rules"]:
            if cond == "quantity == 0" and qty == 0:
                # Товара нет на складе — голубой фон
                self.setStyleSheet(f'background-color: {color};')
                break
            elif cond == "discount > 15" and disc > 15:
                # Скидка больше 15% — зелёный фон #2E8B57 (цвет из задания)
                self.setStyleSheet(f'background-color: {color};')
                break
            elif "price >" in cond and price > float(cond.split(">")[1].strip()):
                self.setStyleSheet(f'background-color: {color};')
                break

        if role == 'admin':
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            # lambda с захватом p=pid — без этого все карточки будут редактировать последний pid
            self.mouseReleaseEvent = lambda e, p=pid: on_edit(p)
            btn = QPushButton('Удалить')
            btn.setFixedHeight(28)
            btn.clicked.connect(lambda _, p=pid: on_del(p))
            lay.addWidget(btn)

class ProductForm(QWidget, Ui_ProductForm):
    # pyqtSignal — сигнал, который испускается после сохранения товара
    saved = pyqtSignal()

    def __init__(self, pid=None):
        super().__init__()
        self.setupUi(self)
        self.pid = pid
        self.img_path = ''

        # Загружаем категории и поставщики из БД в выпадающие списки
        self.cats = sql(f"SELECT id, name FROM {CONFIG['categories_table']}")
        self.sups = sql(f"SELECT id, name FROM {CONFIG['suppliers_table']}")
        for _, n in self.cats:
            self.f.addItem(n)
        for _, n in self.sups:
            self.h.addItem(n)

        # Переименовываем подписи полей согласно теме
        self.label_e.setText(CONFIG["field_labels"].get("name", "Название") + ":")
        self.label_f.setText(CONFIG["field_labels"].get("category_name", "Категория") + ":")
        self.label_g.setText(CONFIG["field_labels"].get("description", "Описание") + ":")
        self.label_h.setText(CONFIG["field_labels"].get("supplier_name", "Поставщик") + ":")
        self.label_i.setText(CONFIG["field_labels"].get("price", "Цена") + ":")
        self.label_j.setText(CONFIG["field_labels"].get("unit", "Ед.изм") + ":")
        self.label_k.setText(CONFIG["field_labels"].get("quantity", "Кол-во") + ":")
        self.label_l.setText(CONFIG["field_labels"].get("discount", "Скидка") + ":")

        # Скрываем поля которые не используются в данной теме
        if CONFIG["price_field"] is None:
            self.label_i.setVisible(False)
            self.i.setVisible(False)
        if CONFIG["discount_field"] is None:
            self.label_l.setVisible(False)
            self.l.setVisible(False)
        if CONFIG["quantity_field"] is None:
            self.label_k.setVisible(False)
            self.k.setVisible(False)
        # Если в теме нет поля "unit" (например, библиотека) — скрываем
        if "unit" not in CONFIG["product_columns"]:
            self.label_j.setVisible(False)
            self.j.setVisible(False)

        if pid:
            self.setWindowTitle('Редактировать')
            self.label_id_lbl.setVisible(True)
            self.label_id_val.setVisible(True)
            self.label_id_val.setText(str(pid))
            self.load()
        else:
            self.setWindowTitle('Добавить')

        self.n.clicked.connect(self.pick)
        self.o.clicked.connect(self.save)

    def load(self):
        # Загружаем данные товара из БД в поля формы
        cols = ", ".join(CONFIG['product_columns'])
        q = f"""SELECT p.id, {cols}, p.{CONFIG['category_fk']}, p.{CONFIG['supplier_fk']}, c.name, s.name
                 FROM {CONFIG['product_table']} p
                 JOIN {CONFIG['categories_table']} c ON p.{CONFIG['category_fk']}=c.id
                 JOIN {CONFIG['suppliers_table']} s ON p.{CONFIG['supplier_fk']}=s.id
                 WHERE p.id=%s"""
        r = sql(q, (self.pid,), one=True)
        if not r:
            return
        offset = 1
        col_data = {CONFIG['product_columns'][i]: r[offset+i] for i in range(len(CONFIG['product_columns']))}
        cat_id = r[offset + len(CONFIG['product_columns'])]
        sup_id = r[offset + len(CONFIG['product_columns']) + 1]

        # Заполняем текстовые поля
        self.e.setText(str(col_data.get('name', col_data.get('title', col_data.get('address', '')))))
        self.g.setText(str(col_data.get('description', '')))
        self.j.setText(str(col_data.get('unit', 'шт')))
        if CONFIG["price_field"] is not None:
            self.i.setValue(float(col_data.get(CONFIG["price_field"], 0)))
        if CONFIG["quantity_field"] is not None:
            self.k.setValue(int(col_data.get(CONFIG["quantity_field"], 0)))
        if CONFIG["discount_field"] is not None:
            self.l.setValue(float(col_data.get(CONFIG["discount_field"], 0)))
        self.img_path = col_data.get(CONFIG["image_field"], '')

        # enumerate нужен чтобы найти индекс категории по id и выставить его в ComboBox
        for i, (cid, _) in enumerate(self.cats):
            if cid == cat_id:
                self.f.setCurrentIndex(i)
                break
        for i, (sid, _) in enumerate(self.sups):
            if sid == sup_id:
                self.h.setCurrentIndex(i)
                break
        if self.img_path and os.path.exists(self.img_path):
            self.m.setPixmap(QPixmap(self.img_path).scaled(100, 70))

    def pick(self):
        # Открываем диалог выбора фото
        path, _ = QFileDialog.getOpenFileName(self, 'Фото', '', 'Images (*.png *.jpg *.jpeg)')
        if not path:
            return
        dest = os.path.join('images', os.path.basename(path))
        # Удаляем старую картинку товара если она отличается от новой
        if self.img_path and os.path.exists(self.img_path) and self.img_path != dest:
            os.remove(self.img_path)
        # Масштабируем картинку до 300x200 и сохраняем в папку images/
        QImage(path).scaled(300, 200, Qt.AspectRatioMode.KeepAspectRatio).save(dest)
        self.img_path = dest
        self.m.setPixmap(QPixmap(dest).scaled(100, 70))

    def save(self):
        name_val = self.e.text().strip()
        if not name_val:
            warn(self, 'Название не может быть пустым')
            return
        cat_id = self.cats[self.f.currentIndex()][0]
        sup_id = self.sups[self.h.currentIndex()][0]
        price = self.i.value() if CONFIG["price_field"] is not None else 0
        qty = self.k.value() if CONFIG["quantity_field"] is not None else 0
        disc = self.l.value() if CONFIG["discount_field"] is not None else 0
        unit = self.j.text()
        desc = self.g.text()

        cols = CONFIG['product_columns'] + [CONFIG['category_fk'], CONFIG['supplier_fk']]
        values = []
        for c in CONFIG['product_columns']:
            if c == 'name' or c == 'title' or c == 'address':
                values.append(name_val)
            elif c == 'description':
                values.append(desc)
            elif c == 'price':
                values.append(price)
            elif c == 'unit':
                values.append(unit)
            elif c == 'quantity' or c == 'stock':
                values.append(qty)
            elif c == 'discount':
                values.append(disc)
            elif c == 'image_path':
                values.append(self.img_path)
            else:
                values.append(None)
        values.append(cat_id)
        values.append(sup_id)

        # Убираем поля которые не используются в данной теме
        actual_cols = []
        actual_vals = []
        for col, val in zip(cols, values):
            if (col == 'discount' and CONFIG["discount_field"] is None) or \
               (col == 'quantity' and CONFIG["quantity_field"] is None) or \
               (col == 'price' and CONFIG["price_field"] is None):
                continue
            actual_cols.append(col)
            actual_vals.append(val)

        if self.pid:
            set_clause = ", ".join([f"{c}=%s" for c in actual_cols])
            sql(f"UPDATE {CONFIG['product_table']} SET {set_clause} WHERE id=%s", (*actual_vals, self.pid))
        else:
            placeholders = ", ".join(["%s"] * len(actual_cols))
            sql(f"INSERT INTO {CONFIG['product_table']} ({', '.join(actual_cols)}) VALUES ({placeholders})", actual_vals)

        # Испускаем сигнал saved — главное окно поймает его и обновит список товаров
        self.saved.emit()
        self.close()

class MainWin(QWidget, Ui_MainWin):
    # Переменная класса — одна на всех, не даёт открыть две формы сразу
    edit_form = None

    def __init__(self, name, role, lw):
        super().__init__()
        self.setupUi(self)
        self.role = role
        self.lw = lw
        self.setWindowTitle(CONFIG['app_title'])
        self.t.setText(name)

        # Показываем поиск/фильтр только менеджеру и администратору
        for w in (self.p, self.q, self.r):
            w.setVisible(role in ('manager', 'admin'))
        # Кнопка добавления только для администратора
        self.s.setVisible(role == 'admin')

        # Заполняем выпадающий список фильтра поставщиков
        filter_values = sql(f"SELECT DISTINCT s.name FROM {CONFIG['product_table']} p "
                            f"JOIN {CONFIG['suppliers_table']} s ON p.{CONFIG['supplier_fk']}=s.id")
        self.r.clear()
        self.r.addItem(f'Все {CONFIG["field_labels"].get("supplier_name", "Поставщики")}')
        for (val,) in filter_values:
            self.r.addItem(val)

        self.u.clicked.connect(self.logout)
        self.p.textChanged.connect(self.refresh)
        self.q.currentIndexChanged.connect(self.refresh)
        self.r.currentIndexChanged.connect(self.refresh)
        self.s.clicked.connect(lambda: self.form(None))
        self.refresh()

    def refresh(self):
        # Очищаем все виджеты из layout перед перерисовкой списка
        while self.cardsLayout.count():
            w = self.cardsLayout.takeAt(0).widget()
            if w:
                w.deleteLater()

        # Строим SQL запрос динамически из CONFIG
        select_cols = ["p.id"] + [f"p.{c}" for c in CONFIG['product_columns']] + [f"c.name", f"s.name"]
        q = f"SELECT {', '.join(select_cols)} FROM {CONFIG['product_table']} p"
        q += f" JOIN {CONFIG['categories_table']} c ON p.{CONFIG['category_fk']}=c.id"
        q += f" JOIN {CONFIG['suppliers_table']} s ON p.{CONFIG['supplier_fk']}=s.id"
        params = []
        conditions = []

        if self.role in ('manager', 'admin'):
            search_text = self.p.text().strip()
            if search_text:
                # LIKE с % с обеих сторон — поиск вхождения подстроки
                search_cond = " OR ".join([f"p.{f} LIKE %s" for f in CONFIG["search_fields"] if f in CONFIG['product_columns']])
                conditions.append(f"({search_cond})")
                params.extend([f'%{search_text}%'] * len(CONFIG["search_fields"]))
            filter_val = self.r.currentText()
            if filter_val != f'Все {CONFIG["field_labels"].get("supplier_name", "Поставщики")}':
                conditions.append("s.name=%s")
                params.append(filter_val)

        if conditions:
            q += " WHERE " + " AND ".join(conditions)

        sort_idx = self.q.currentIndex()
        if sort_idx == 1 and CONFIG['sort_field']:
            q += f" ORDER BY p.{CONFIG['sort_field']} ASC"
        elif sort_idx == 2 and CONFIG['sort_field']:
            q += f" ORDER BY p.{CONFIG['sort_field']} DESC"

        try:
            rows = sql(q, params)
        except Exception as e:
            err(self, e)
            return

        # Для каждой строки из БД создаём карточку
        for row in rows:
            data = {"id": row[0]}
            for i, col in enumerate(CONFIG['product_columns']):
                data[col] = row[i+1]
            data["category_name"] = row[-2]
            data["supplier_name"] = row[-1]
            card = Card(data, self.role, self.form, self.delete)
            self.cardsLayout.addWidget(card)

    def form(self, pid):
        # Если форма уже открыта — просто поднимаем её наверх, не открываем новую
        if MainWin.edit_form and MainWin.edit_form.isVisible():
            MainWin.edit_form.raise_()
            return
        MainWin.edit_form = ProductForm(pid)
        MainWin.edit_form.saved.connect(self.refresh)
        MainWin.edit_form.show()

    def delete(self, pid):
        if QMessageBox.question(self, 'Удаление', 'Удалить?',
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            sql(f"DELETE FROM {CONFIG['product_table']} WHERE id=%s", (pid,))
        except Exception as e:
            err(self, e)
            return
        self.refresh()

    def logout(self):
        # Очищаем поля входа и показываем окно авторизации снова
        self.lw.a.clear()
        self.lw.b.clear()
        self.lw.show()
        self.close()

if __name__ == '__main__':
    os.makedirs('images', exist_ok=True)
    # Создаём заглушку если её нет
    if not os.path.exists('images/picture.png'):
        img = QImage(80, 55, QImage.Format.Format_RGB32)
        img.fill(Qt.GlobalColor.lightGray)
        img.save('images/picture.png')
    app = QApplication(sys.argv)
    w = LoginWin()
    w.show()
    sys.exit(app.exec())
