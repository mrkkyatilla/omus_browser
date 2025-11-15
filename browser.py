import sys
import json
import os
from datetime import datetime
from PySide6.QtCore import QUrl, QCoreApplication, Slot, QSize, Qt
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QToolBar, QLineEdit, QPushButton, QStyle,
    QTabWidget, QWidget, QVBoxLayout, QMessageBox, QFileDialog,
    QSplitter, QInputDialog, QHBoxLayout, QListWidget # YENİ: QHBoxLayout
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import (
    QWebEngineProfile, QWebEnginePage, 
    QWebEngineDownloadRequest
)
from PySide6.QtGui import QIcon, QAction, QKeySequence, QActionGroup # YENİ: QActionGroup

# --- JSON Veritabanı Dosyaları ---
BOOKMARKS_FILE = "bookmarks.json"
HISTORY_FILE = "history.json"
DOWNLOADS_FILE = "downloads.json"
CRYPTO_APPS_FILE = "crypto_apps.json"

# Yeni sekme taleplerini yakalamak için (Önceki kodla aynı)
class CryptoWebPage(QWebEnginePage):
    def __init__(self, profile, parent=None):
        super().__init__(profile, parent)
        self.main_window = None 
    def createWindow(self, windowType):
        if windowType == QWebEnginePage.WebBrowserTab or \
           windowType == QWebEnginePage.WebBrowserWindow:
            if self.main_window:
                new_tab_index = self.main_window.add_new_tab(label="Yükleniyor...")
                new_browser = self.main_window.tab_widget.widget(new_tab_index)
                return new_browser.page() 
        return super().createWindow(windowType)

# --- Ana Tarayıcı Sınıfı ---
class ProfessionalBrowser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mor Gri Profesyonel Tarayıcı v7 (Akıllı Kenar Çubuğu)")
        self.setGeometry(100, 100, 1400, 800)
        self.download_items = []
        self.style_icons = self.style().standardIcon
        
        # 1. Menü Çubuğu
        self.menu_bar = self.menuBar()
        self.bookmarks_menu = self.menu_bar.addMenu("Yer İmleri")
        self.history_menu = self.menu_bar.addMenu("Geçmiş")
        self.downloads_menu = self.menu_bar.addMenu("İndirilenler")
        self.crypto_menu = self.menu_bar.addMenu("Kripto")
        self.manage_crypto_action = QAction("Yeni Kripto Uygulaması Ekle", self)
        self.manage_crypto_action.triggered.connect(self.manage_crypto_apps)
        self.crypto_menu.addAction(self.manage_crypto_action)

        # 2. Ana Araç Çubuğu (Üst)
        self.toolbar = QToolBar("Ana Araç Çubuğu")
        self.toolbar.setIconSize(QSize(22, 22))
        self.addToolBar(self.toolbar)
        # ... (Geri, İleri, Yenile vb. düğmeler - Değişiklik yok)
        self.back_btn = QAction(self.style_icons(QStyle.StandardPixmap.SP_ArrowBack), "Geri", self)
        self.toolbar.addAction(self.back_btn)
        self.forward_btn = QAction(self.style_icons(QStyle.StandardPixmap.SP_ArrowForward), "İleri", self)
        self.toolbar.addAction(self.forward_btn)
        self.reload_btn = QAction(self.style_icons(QStyle.StandardPixmap.SP_BrowserReload), "Yenile", self)
        self.toolbar.addAction(self.reload_btn)
        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("Web adresi girin veya arayın...")
        self.url_bar.returnPressed.connect(self.navigate_to_url)
        self.toolbar.addWidget(self.url_bar)
        self.add_bookmark_btn = QAction(self.style_icons(QStyle.StandardPixmap.SP_DialogYesButton), "Yer İmlerine Ekle", self)
        self.add_bookmark_btn.triggered.connect(self.add_bookmark)
        self.toolbar.addAction(self.add_bookmark_btn)
        self.add_tab_btn = QAction(self.style_icons(QStyle.StandardPixmap.SP_FileIcon), "+", self)
        self.add_tab_btn.triggered.connect(lambda _: self.add_new_tab())
        self.toolbar.addAction(self.add_tab_btn)

        # 3. Ana Profil
        self.profile = QWebEngineProfile.defaultProfile()
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies)
        self.profile.downloadRequested.connect(self.on_download_requested)

        # --- YENİ YAPI: Ana Arayüz (QSplitter) ---
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 4. Sol Taraf (Kenar Çubuğu Konteyneri)
        self.sidebar_container = QWidget()
        self.sidebar_layout = QHBoxLayout(self.sidebar_container)
        self.sidebar_layout.setContentsMargins(0, 0, 0, 0)
        self.sidebar_layout.setSpacing(0)

        # 4a. Kripto İkon Çubuğu (En Sol)
        self.crypto_icon_bar = QToolBar("Kripto")
        self.crypto_icon_bar.setObjectName("CryptoSidebar") # CSS'te hedeflemek için
        self.crypto_icon_bar.setOrientation(Qt.Orientation.Vertical)
        self.crypto_icon_bar.setIconSize(QSize(32, 32)) # Daha büyük ikonlar
        
        # Kripto ikonlarının "radio button" gibi çalışması için
        self.crypto_action_group = QActionGroup(self)
        self.crypto_action_group.setExclusive(True)

        # 4b. Kripto Web Paneli (İkon çubuğunun sağı)
        self.sidebar_web_view = QWebEngineView()
        self.sidebar_web_view.setObjectName("SidebarWebView")
        self.sidebar_page = CryptoWebPage(self.profile, self.sidebar_web_view)
        self.sidebar_page.main_window = self 
        self.sidebar_web_view.setPage(self.sidebar_page)
        
        # Sol paneli birleştir
        self.sidebar_layout.addWidget(self.crypto_icon_bar)
        self.sidebar_layout.addWidget(self.sidebar_web_view, 1) # 1 = Esneme payı

        # 5. Sağ Taraf (Ana Tarayıcı - Sekmeler)
        self.tab_widget = QTabWidget()
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.setTabsClosable(True)
        self.tab_widget.tabCloseRequested.connect(self.close_tab)
        self.tab_widget.currentChanged.connect(self.tab_changed)

        # 6. Splitter'ı Ayarla ve Merkeze Al
        self.main_splitter.addWidget(self.sidebar_container)
        self.main_splitter.addWidget(self.tab_widget)
        self.main_splitter.setSizes([400, 1000]) # Sol (400px), Sağ (1000px)
        self.main_splitter.setStretchFactor(1, 1) 
        self.setCentralWidget(self.main_splitter)

        # 7. Kısayolları Ekle
        self.setup_shortcuts()

        # 8. Tarayıcıyı Başlat
        self.load_crypto_apps() # YENİ: Önce bunu yükle
        self.add_new_tab(QUrl("https://www.google.com"), "Google")
        self.load_bookmarks()
        self.load_history()
        self.load_downloads_menu()

    def setup_shortcuts(self):
        # Yeni Sekme: Ctrl+T
        self.new_tab_shortcut = QAction("Yeni Sekme", self)
        self.new_tab_shortcut.setShortcut(QKeySequence("Ctrl+T"))
        self.new_tab_shortcut.triggered.connect(lambda: self.add_new_tab())
        self.addAction(self.new_tab_shortcut)

        # Sekmeyi Kapat: Ctrl+W
        self.close_tab_shortcut = QAction("Sekmeyi Kapat", self)
        self.close_tab_shortcut.setShortcut(QKeySequence("Ctrl+W"))
        self.close_tab_shortcut.triggered.connect(self.close_current_tab)
        self.addAction(self.close_tab_shortcut)
        
        # YENİ: Yenile: F5
        self.reload_shortcut = QAction("Yenile", self)
        self.reload_shortcut.setShortcut(QKeySequence("F5"))
        self.reload_shortcut.triggered.connect(self.reload_current_tab)
        self.addAction(self.reload_shortcut)

    def close_current_tab(self):
        self.close_tab(self.tab_widget.currentIndex())

    def reload_current_tab(self):
        """Kısayol için: Aktif sekmeyi yeniler."""
        browser = self.current_browser()
        if browser:
            browser.reload()

    # --- Kripto Kenar Çubuğu Fonksiyonları (YENİDEN YAZILDI) ---

    def load_crypto_apps(self):
        """crypto_apps.json dosyasından uygulamaları ikon çubuğuna yükler."""
        self.crypto_icon_bar.clear()
        self.crypto_action_group.actions().clear() # Grubu temizle

        # 1. Her zaman en üstte "Yeni Ekle" düğmesi olsun
        add_app_action = QAction(self.style_icons(QStyle.StandardPixmap.SP_FileDialogNewFolder), "Yeni Uygulama Ekle", self)
        add_app_action.triggered.connect(self.manage_crypto_apps)
        self.crypto_icon_bar.addAction(add_app_action)
        self.crypto_icon_bar.addSeparator()

        # 2. JSON'dan uygulamaları yükle
        if not os.path.exists(CRYPTO_APPS_FILE):
            # İlk çalıştırma için örnek ekle
            self.save_crypto_app("MetaMask Portfolio", "https://portfolio.metamask.io/")
            self.save_crypto_app("Uniswap", "https://app.uniswap.org/")
            return # save_crypto_app zaten bu fonksiyonu tekrar çağıracak

        try:
            with open(CRYPTO_APPS_FILE, "r", encoding="utf-8") as f:
                apps = json.load(f)
            
            first_action = None
            for app in apps:
                # Geçici ikon (SP_ComputerIcon) kullanıyoruz.
                # Daha iyi bir görünüm için: action.setIcon(QIcon("icons/uniswap.png"))
                action = QAction(self.style_icons(QStyle.StandardPixmap.SP_ComputerIcon), app['name'], self)
                action.setToolTip(app['name'])
                action.setCheckable(True) # Seçilebilir yap
                
                url = app['url'] # Lambda'nın doğru değeri yakalaması için
                action.triggered.connect(lambda _, u=url: self.sidebar_web_view.setUrl(QUrl(u)))
                
                self.crypto_icon_bar.addAction(action)
                self.crypto_action_group.addAction(action) # Gruba ekle
                
                if first_action is None:
                    first_action = action

            # İlk uygulamayı varsayılan olarak aç ve seç
            if first_action:
                first_action.trigger() # Tetikle (Bu hem URL'yi açar hem de 'checked' yapar)
                
        except Exception as e:
            print(f"Kripto uygulamaları yüklenirken hata: {e}")

    def save_crypto_app(self, name, url):
        """Yeni bir kripto uygulamasını JSON'a kaydeder."""
        apps = []
        if os.path.exists(CRYPTO_APPS_FILE):
            try:
                with open(CRYPTO_APPS_FILE, "r", encoding="utf-8") as f:
                    apps = json.load(f)
            except: pass 
        if any(app['url'] == url for app in apps): return 
        apps.append({"name": name, "url": url})
        try:
            with open(CRYPTO_APPS_FILE, "w", encoding="utf-8") as f:
                json.dump(apps, f, indent=4, ensure_ascii=False)
            self.load_crypto_apps() # Listeyi anında güncelle
        except Exception as e:
            QMessageBox.warning(self, "Hata", f"Uygulama kaydedilirken hata: {e}")

    def manage_crypto_apps(self):
        """Yeni kripto uygulaması eklemek için diyalog açar."""
        name, ok1 = QInputDialog.getText(self, "Kripto Uygulaması Ekle", "Uygulama Adı (örn: Uniswap):")
        if ok1 and name:
            url, ok2 = QInputDialog.getText(self, "Kripto Uygulaması Ekle", f"{name} için URL (örn: https://app.uniswap.org):")
            if ok2 and url:
                if not url.startswith("http"): url = "https://" + url
                self.save_crypto_app(name, url)

    # --- Sekme Fonksiyonları (Önceki kodla aynı) ---
    def add_new_tab(self, qurl=None, label="Yeni Sekme"):
        if qurl is None: qurl = QUrl("https://www.google.com")
        browser = QWebEngineView()
        page = CryptoWebPage(self.profile, browser)
        page.main_window = self 
        browser.setPage(page)
        browser.setUrl(qurl)
        i = self.tab_widget.addTab(browser, label)
        self.tab_widget.setCurrentIndex(i)
        browser.urlChanged.connect(lambda url, b=browser: self.update_url_bar(url, b))
        browser.titleChanged.connect(lambda title, b=browser: self.update_tab_title(title, b))
        browser.loadFinished.connect(self.on_load_finished)
        return i 

    @Slot(int)
    def close_tab(self, index):
        if index < 0 or index >= self.tab_widget.count(): return
        if self.tab_widget.count() > 1: self.tab_widget.removeTab(index)
        else: self.close() 

    def tab_changed(self, index):
        browser = self.current_browser()
        if browser:
            self.update_url_bar(browser.url(), browser)
            self.update_navigation_buttons()
    def update_tab_title(self, title, browser):
        index = self.tab_widget.indexOf(browser)
        if index != -1: self.tab_widget.setTabText(index, title[:20]) 
    def update_url_bar(self, url, browser):
        if browser == self.current_browser():
            self.url_bar.setText(url.toString())
            self.update_navigation_buttons()
    def update_navigation_buttons(self):
        browser = self.current_browser()
        if browser:
            self.back_btn.setEnabled(browser.page().history().canGoBack())
            self.forward_btn.setEnabled(browser.page().history().canGoForward())
            try: self.back_btn.triggered.disconnect() 
            except: pass
            try: self.forward_btn.triggered.disconnect()
            except: pass
            try: self.reload_btn.triggered.disconnect()
            except: pass
            self.back_btn.triggered.connect(browser.back)
            self.forward_btn.triggered.connect(browser.forward)
            self.reload_btn.triggered.connect(browser.reload)
    def navigate_to_url(self):
        browser = self.current_browser()
        if browser:
            url_text = self.url_bar.text()
            if "." not in url_text and " " in url_text or not (url_text.startswith("http") or "." in url_text):
                url = QUrl(f"https://www.google.com/search?q={url_text.replace(' ', '+')}")
            else:
                if not url_text.startswith("http://") and not url_text.startswith("https://"):
                    url_text = "https://" + url_text
                url = QUrl(url_text)
            browser.setUrl(url)
    def current_browser(self):
        return self.tab_widget.currentWidget()

    # --- JSON Yer İmleri Fonksiyonları (Önceki kodla aynı) ---
    def load_bookmarks(self):
        self.bookmarks_menu.clear()
        add_bm_action = QAction("Bu Sayfayı Yer İmlerine Ekle", self)
        add_bm_action.triggered.connect(self.add_bookmark)
        self.bookmarks_menu.addAction(add_bm_action)
        self.bookmarks_menu.addSeparator()
        if not os.path.exists(BOOKMARKS_FILE): return 
        try:
            with open(BOOKMARKS_FILE, "r", encoding="utf-8") as f:
                bookmarks = json.load(f)
            for bm in bookmarks:
                action = QAction(bm['title'], self)
                action.triggered.connect(lambda _, url=bm['url']: self.add_new_tab(QUrl(url), bm['title']))
                self.bookmarks_menu.addAction(action)
        except Exception as e: print(f"Yer imleri yüklenirken hata: {e}")
    def add_bookmark(self):
        browser = self.current_browser()
        if not browser: return
        title = browser.title()
        url = browser.url().toString()
        if not title or not url: return
        bookmarks = []
        if os.path.exists(BOOKMARKS_FILE):
            try:
                with open(BOOKMARKS_FILE, "r", encoding="utf-8") as f:
                    bookmarks = json.load(f)
            except Exception as e: print(f"Yer imleri okunurken hata: {e}")
        if any(bm['url'] == url for bm in bookmarks):
            QMessageBox.information(self, "Bilgi", f"'{title}' zaten yer imlerinizde.")
            return
        bookmarks.append({"title": title, "url": url})
        try:
            with open(BOOKMARKS_FILE, "w", encoding="utf-8") as f:
                json.dump(bookmarks, f, indent=4, ensure_ascii=False)
            self.load_bookmarks()
            QMessageBox.information(self, "Başarıılı", f"'{title}' yer imlerine eklendi!")
        except Exception as e: QMessageBox.warning(self, "Hata", f"Yer imi kaydedilirken hata oluştu: {e}")

    # --- Geçmiş (History) Fonksiyonları (Önceki kodla aynı) ---
    @Slot(bool)
    def on_load_finished(self, ok):
        if not ok: return 
        try:
            browser = self.sender()
            if browser and isinstance(browser, QWebEngineView):
                if browser == self.sidebar_web_view: return 
                title = browser.title()
                url = browser.url().toString()
                if not url or url == "about:blank" or url.startswith("https://www.google.com/search"): return
                self.save_to_history(title, url)
        except Exception as e: print(f"on_load_finished hatası: {e}")
    def save_to_history(self, title, url):
        history = []
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except Exception as e: print(f"Geçmiş okunurken hata: {e}")
        if history and history[-1]['url'] == url: return
        timestamp = datetime.now().isoformat()
        history.append({"title": title, "url": url, "timestamp": timestamp})
        history = history[-200:]
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=4, ensure_ascii=False)
            self.load_history()
        except Exception as e: print(f"Geçmiş kaydedilirken hata: {e}")
    def load_history(self):
        self.history_menu.clear()
        clear_action = QAction("Geçmişi Temizle", self)
        clear_action.triggered.connect(self.clear_history)
        self.history_menu.addAction(clear_action)
        self.history_menu.addSeparator()
        if not os.path.exists(HISTORY_FILE): return
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
            for item in reversed(history[-20:]):
                title = item['title']
                if not title: title = "Başlıksız Sayfa"
                display_title = title[:50] + "..." if len(title) > 50 else title
                action = QAction(display_title, self)
                action.setToolTip(f"{item['url']}\n{item['timestamp']}")
                action.triggered.connect(lambda _, url=item['url'], t=item['title']: self.add_new_tab(QUrl(url), t))
                self.history_menu.addAction(action)
        except Exception as e: print(f"Geçmiş yüklenirken hata: {e}")
    def clear_history(self):
        reply = QMessageBox.question(self, "Geçmişi Temizle",
                                     "Tüm gezinme geçmişinizi silmek istediğinizden emin misiniz?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            if os.path.exists(HISTORY_FILE):
                try:
                    os.remove(HISTORY_FILE)
                    self.load_history()
                    QMessageBox.information(self, "Başarılı", "Gezinme geçmişi silindi.")
                except Exception as e: QMessageBox.warning(self, "Hata", f"Geçmiş silinirken hata: {e}")

    # --- İndirme (Download) Fonksiyonları (Önceki kodla aynı) ---
    @Slot(QWebEngineDownloadRequest)
    def on_download_requested(self, download_item: QWebEngineDownloadRequest):
        suggested_name = download_item.suggestedFileName()
        options = QFileDialog.Options()
        save_path, _ = QFileDialog.getSaveFileName(self, "Dosyayı Kaydet", suggested_name, "Tüm Dosyalar (*.*)", options=options)
        if save_path:
            download_item.setPath(save_path)
            download_item.accept()
            download_item.finished.connect(lambda: self.log_download_finished(download_item))
            self.download_items.append(download_item)
            QMessageBox.information(self, "İndirme Başladı", f"'{suggested_name}' indiriliyor.")
        else:
            download_item.cancel()
    def log_download_finished(self, download_item: QWebEngineDownloadRequest):
        if download_item.state() == QWebEngineDownloadRequest.State.DownloadCompleted:
            file_path = download_item.path()
            file_name = os.path.basename(file_path)
            url = download_item.url().toString()
            timestamp = datetime.now().isoformat()
            downloads = []
            if os.path.exists(DOWNLOADS_FILE):
                try:
                    with open(DOWNLOADS_FILE, "r", encoding="utf-8") as f:
                        downloads = json.load(f)
                except Exception as e: print(f"İndirilenler okunurken hata: {e}")
            downloads.append({"name": file_name, "path": file_path, "url": url, "timestamp": timestamp})
            try:
                with open(DOWNLOADS_FILE, "w", encoding="utf-8") as f:
                    json.dump(downloads, f, indent=4, ensure_ascii=False)
                self.load_downloads_menu()
            except Exception as e: print(f"İndirilenler kaydedilirken hata: {e}")
        if download_item in self.download_items:
            self.download_items.remove(download_item)
    def load_downloads_menu(self):
        self.downloads_menu.clear()
        if not os.path.exists(DOWNLOADS_FILE): return
        try:
            with open(DOWNLOADS_FILE, "r", encoding="utf-8") as f:
                downloads = json.load(f)
            for item in reversed(downloads[-20:]):
                action = QAction(item['name'], self)
                action.setToolTip(f"{item['path']}\n{item['timestamp']}")
                self.downloads_menu.addAction(action)
        except Exception as e: print(f"İndirilenler menüsü yüklenirken hata: {e}")

# --- Uygulamayı Başlatma ---
if __name__ == "__main__":
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    try:
        with open("style.qss", "r") as f:
            style_sheet = f.read()
            app.setStyleSheet(style_sheet)
    except FileNotFoundError:
        print("Uyarı: 'style.qss' dosyası bulunamadı. Varsayılan tema kullanılacak.")
    except Exception as e:
        print(f"Stil dosyası yüklenirken hata: {e}")

    window = ProfessionalBrowser()
    window.show()
    sys.exit(app.exec())