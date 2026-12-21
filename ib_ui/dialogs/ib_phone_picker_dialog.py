import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
import win32com.client
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_icons import IconProvider
from ib_core.ib_safety_utils import is_system_or_excluded_folder


class PhoneFolderPickerDialog(ctk.CTkToplevel):
    """Bağlı mobil cihazın klasör ağacından kaynak klasör seçmek için kullanılan yardımcı pencere."""

    def __init__(self, parent, app_ref, on_select_callback, mtp_device=None):
        """Klasör seçici penceresini başlatır ve doğrudan bağlı MTP cihazının klasör ağacını yükler."""
        super().__init__(parent)
        self.app_ref = app_ref
        self.on_select_callback = on_select_callback
        self.mtp_device = mtp_device
        self.shell = getattr(app_ref, "shell", None)

        self.title("📱 Telefondan Kaynak Klasör Seçin")
        self.geometry("560x520")
        self.transient(parent)
        self.grab_set()

        self.build_ui()
        self.populate_initial_tree()

    def build_ui(self):
        """Pencere bileşenlerini oluşturur."""
        header = ctk.CTkLabel(
            self,
            text="📱 Yedeklenecek Telefon Klasörünü Seçin",
            font=ctk.CTkFont(size=15, weight="bold")
        )
        header.pack(padx=15, pady=(12, 6), anchor="w")

        tree_container = tk.Frame(self, bg="#2b2b2b")
        tree_container.pack(fill="both", expand=True, padx=15, pady=8)

        scroll = ttk.Scrollbar(tree_container)
        scroll.pack(side="right", fill="y")

        self.picker_tree = ttk.Treeview(
            tree_container,
            yscrollcommand=scroll.set,
            selectmode="browse",
            show="tree"
        )
        self.picker_tree.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.picker_tree.yview)

        self.picker_tree.bind("<<TreeviewOpen>>", self.on_node_expand)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=15, pady=(4, 12))

        cancel_btn = ctk.CTkButton(
            btn_frame,
            text="İptal",
            fg_color="#555555",
            hover_color="#444444",
            width=110,
            command=self.destroy
        )
        cancel_btn.pack(side="right", padx=(8, 0))

        select_btn = ctk.CTkButton(
            btn_frame,
            text="✅ Bu Klasörü Seç",
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            width=150,
            command=self.confirm_selection
        )
        select_btn.pack(side="right")

    def populate_initial_tree(self):
        """Ana ekrandan bağımsız olarak bağlı MTP cihazının kök klasörlerini doğrudan yükler."""
        if not self.mtp_device:
            mtp_devices = MTPService.get_mtp_devices()
            self.mtp_device = mtp_devices[0] if mtp_devices else None

        if not self.mtp_device:
            messagebox.showwarning(
                "Uyarı",
                "Bağlı bir telefon (MTP) cihazı bulunamadı.\nLütfen telefonu bağlayıp kilidini açın.",
                parent=self
            )
            return

        try:
            if not self.shell:
                self.shell = win32com.client.Dispatch("Shell.Application")

            this_pc = self.shell.Namespace(17)
            device_name = self.mtp_device["name"]
            items = list(this_pc.Items())
            target_device = next(
                (item for item in items if item.Name.lower() == device_name.lower()),
                None
            ) or next(
                (item for item in items if device_name.lower() in item.Name.lower()),
                None
            )
            if not target_device:
                messagebox.showwarning(
                    "Uyarı",
                    f"Seçili MTP cihazına erişilemedi: {device_name}\nLütfen cihazın bağlı ve kilidinin açık olduğundan emin olun.",
                    parent=self
                )
                return

            device_folder = target_device.GetFolder
            root_added = False
            for item in device_folder.Items():
                if MTPService.is_real_folder(item):
                    folder_name = item.Name
                    if any(kw in folder_name.lower() for kw in ['dahili', 'internal', 'storage', 'phone']):
                        root_id = self.picker_tree.insert(
                            "", "end", text=f" {folder_name}",
                            image=IconProvider.get_icon(self, "phone"), values=(folder_name,), open=True
                        )
                        self.load_picker_subfolders(item.GetFolder, root_id)
                        root_added = True
                        break

            if not root_added:
                root_id = self.picker_tree.insert(
                    "", "end", text=f" {device_name}",
                    image=IconProvider.get_icon(self, "phone"), values=(device_name,), open=True
                )
                self.load_picker_subfolders(device_folder, root_id)
        except Exception as exc:
            messagebox.showerror("Hata", f"Telefon klasörleri okunamadı: {exc}", parent=self)

    def get_node_path_parts(self, item_id):
        """Seçili ağaç düğümünden tam klasör yolu listesini oluşturur."""
        parts = []
        curr = item_id
        while curr:
            vals = self.picker_tree.item(curr)["values"]
            if vals and len(vals) > 0 and vals[0] is not None and str(vals[0]):
                parts.insert(0, str(vals[0]))
            curr = self.picker_tree.parent(curr)
        return parts

    def on_node_expand(self, event):
        """Alt klasör genişletildiğinde dummy düğüm varsa gerçek alt klasörleri yükler."""
        item_id = self.picker_tree.focus()
        if not item_id:
            sel = self.picker_tree.selection()
            item_id = sel[0] if sel else ""
        if not item_id:
            return
        children = self.picker_tree.get_children(item_id)
        if children and len(children) == 1 and self.picker_tree.item(children[0])["text"] == "...":
            self.picker_tree.delete(children[0])
            path_parts = self.get_node_path_parts(item_id)
            if not self.shell:
                self.shell = win32com.client.Dispatch("Shell.Application")
            folder_obj = MTPService.resolve_folder_object(self.shell, self.mtp_device, path_parts)
            if folder_obj:
                self.load_picker_subfolders(folder_obj, item_id)

    def load_picker_subfolders(self, folder_obj, parent_id):
        """COM klasörünün alt klasörlerini seçici ağaca yükler."""
        try:
            for item in folder_obj.Items():
                try:
                    if MTPService.is_real_folder(item):
                        name = item.Name
                        if not is_system_or_excluded_folder(name):
                            node_id = self.picker_tree.insert(
                                parent_id, "end", text=f" {name}",
                                image=IconProvider.get_icon(self, "folder"), values=(name,)
                            )
                            self.picker_tree.insert(node_id, "end", text="...")
                except Exception:
                    continue
        except Exception:
            pass

    def confirm_selection(self):
        """Seçilen klasör yolunu geri bildirim fonksiyonuna gönderir ve pencereyi kapatır."""
        sel = self.picker_tree.selection()
        if not sel:
            messagebox.showwarning("Uyarı", "Lütfen ağaçtan bir klasör seçin.", parent=self)
            return
        path_parts = self.get_node_path_parts(sel[0])
        if not path_parts:
            return
        self.on_select_callback(path_parts)
        self.destroy()
