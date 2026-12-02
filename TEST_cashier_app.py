from __future__ import annotations

import csv
import os
import re
import threading
import time
from datetime import date, datetime, timedelta
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from utilities.database import Database
from utilities.image_utils import (
    BASE_DIR,
    create_badge_image,
    load_ctk_image,
    process_and_save_product_image,
    sanitize_filename,
)
from utilities.ui_theme import (
    ACCENT,
    ACCENT_DEEP,
    ACCENT_DEEP_HOVER,
    ACCENT_HOVER,
    ACCENT_TEXT,
    BG_CARD,
    BG_DEEPEST,
    BG_PAGE,
    BG_RAISED,
    BG_RAISED_HOVER,
    BORDER_STRONG,
    BORDER_SUBTLE,
    DANGER_BTN,
    DANGER_BTN_HOVER,
    DANGER_SURFACE_HOVER,
    DANGER_TEXT,
    MANAGE_CATEGORIES_OPTION,
    RADIUS_CARD,
    RADIUS_CONTROL,
    RADIUS_PANEL,
    RADIUS_TAG,
    SUCCESS,
    SUCCESS_BTN,
    SUCCESS_BTN_HOVER,
    TEXT_MUTED,
    TEXT_ON_ACCENT,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    bind_enter,
    create_status_dot,
    entry_style as _entry_style,
    format_price,
    format_price_input,
    option_menu_style as _option_menu_style,
    parse_price,
)

ctk.set_appearance_mode("dark")


class DateMaskEntry(ctk.CTkEntry):
    """
    Chytré datumové pole ve formátu DD.MM.RRRR.
    - Po kliknutí se předvyplní dnešní datum (pokud bylo prázdné) a automaticky se označí den.
    - Po napsání čísla automaticky přeskakuje na měsíc a rok bez nutnosti psát tečky.
    - Kliknutím na den, měsíc nebo rok se daná část rovnou označí a lze ji přímo přepsat.
    """

    def __init__(self, master, on_enter_callback=None, **kwargs):
        kwargs.setdefault("placeholder_text", "DD.MM.RRRR")
        for k, v in _entry_style().items():
            kwargs.setdefault(k, v)
        super().__init__(master, **kwargs)
        self._is_active = False
        self._on_enter_callback = on_enter_callback
        self._entry.bind("<FocusIn>", self._on_focus_in)
        self._entry.bind("<Button-1>", self._on_click)
        self._entry.bind("<Key>", self._on_key)

    def _on_focus_in(self, event=None):
        if not self._is_active or not self.get_date_str():
            today_str = date.today().strftime("%d.%m.%Y")
            self._entry.delete(0, "end")
            self._entry.insert(0, today_str)
            self._is_active = True
        self.after(20, self._select_day)

    def _select_day(self):
        self._entry.icursor(0)
        self._entry.select_range(0, 2)

    def _select_month(self):
        self._entry.icursor(3)
        self._entry.select_range(3, 5)

    def _select_year(self):
        self._entry.icursor(6)
        self._entry.select_range(6, 10)

    def _on_click(self, event):
        self.after(20, self._handle_click_cursor)

    def _handle_click_cursor(self):
        try:
            cur = self._entry.index("insert")
        except Exception:
            cur = 0
        if cur <= 2:
            self._select_day()
        elif cur <= 5:
            self._select_month()
        else:
            self._select_year()

    def get_date_str(self) -> str:
        if not self._is_active:
            return ""
        val = self._entry.get().strip()
        return val if val != "DD.MM.RRRR" else ""

    def set_date_str(self, val: str):
        self._entry.delete(0, "end")
        if val:
            self._entry.insert(0, val)
            self._is_active = True
        else:
            self._is_active = False
            if hasattr(self, "_activate_placeholder"):
                self._activate_placeholder()

    def _on_key(self, event):
        if event.keysym in ("Tab", "Escape"):
            return
        if event.keysym in ("Return", "KP_Enter"):
            if self._on_enter_callback:
                self._on_enter_callback()
            return "break"
        if event.keysym in ("Left", "Right", "Up", "Down"):
            return
        if event.keysym == "BackSpace":
            try:
                cur = self._entry.index("insert")
            except Exception:
                cur = 0
            if cur in (3, 6):
                self._entry.icursor(cur - 1)
            return

        if not event.char or not event.char.isdigit():
            return "break"

        digit = event.char
        text = list(self._entry.get())
        if len(text) != 10:
            text = list(date.today().strftime("%d.%m.%Y"))

        try:
            cur = self._entry.index("insert")
        except Exception:
            cur = 0

        if cur in (2, 5):
            cur += 1
        if cur >= 10:
            return "break"

        val = int(digit)
        next_cur = cur + 1

        # 1. Zadávání dne (pozice 0 a 1)
        if cur == 0:
            if val > 3:
                text[0] = "0"
                text[1] = digit
                next_cur = 3
            else:
                text[0] = digit
                next_cur = 1
        elif cur == 1:
            tentative = int(text[0] + digit)
            if tentative > 31:
                text[0] = "3"
                text[1] = "1"
            elif tentative == 0:
                text[0] = "0"
                text[1] = "1"
            else:
                text[1] = digit
            next_cur = 3

        # 2. Zadávání měsíce (pozice 3 a 4)
        elif cur == 3:
            if val > 1:
                text[3] = "0"
                text[4] = digit
                next_cur = 6
            else:
                text[3] = digit
                next_cur = 4
        elif cur == 4:
            tentative = int(text[3] + digit)
            if tentative > 12:
                text[3] = "1"
                text[4] = "2"
            elif tentative == 0:
                text[3] = "0"
                text[4] = "1"
            else:
                text[4] = digit
            next_cur = 6

        # 3. Zadávání roku (pozice 6 až 9)
        elif 6 <= cur <= 9:
            text[cur] = digit
            current_year = date.today().year
            curr_yr_str = str(current_year)
            yr_prefix = "".join(text[6 : cur + 1])
            max_prefix = curr_yr_str[: len(yr_prefix)]
            if int(yr_prefix) > int(max_prefix):
                for i, c in enumerate(curr_yr_str):
                    text[6 + i] = c
                next_cur = 10
            else:
                next_cur = cur + 1

        new_text = "".join(text)
        self._entry.delete(0, "end")
        self._entry.insert(0, new_text)

        if next_cur == 3:
            self._select_month()
        elif next_cur == 6:
            self._select_year()
        elif next_cur <= 9:
            self._entry.icursor(next_cur)
            self._entry.select_clear()
        else:
            self._entry.icursor(10)
            self._entry.select_clear()

        return "break"


class ConfirmDeleteDialog(ctk.CTkToplevel):
    def __init__(self, parent, product_name: str, on_confirm_callback):
        super().__init__(parent)
        self.on_confirm_callback = on_confirm_callback

        self.title("Potvrzení smazání")
        self.geometry("420x192")
        self.resizable(False, False)
        self.configure(fg_color=BG_PAGE)
        self.transient(parent)
        self.grab_set()

        self._build_ui(product_name)

    def _build_ui(self, product_name: str):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(24, 8))

        create_status_dot(header, color=DANGER_TEXT, size=8).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            header,
            text="Smazat položku",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkLabel(
            self,
            text=f"Opravdu chcete odstranit „{product_name}“?",
            font=ctk.CTkFont(size=14),
            text_color=TEXT_SECONDARY,
            anchor="w",
            justify="left",
            wraplength=372,
        ).pack(fill="x", padx=24, pady=(0, 24))

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=24, pady=(0, 20))

        ctk.CTkButton(
            btn_frame,
            text="Zrušit",
            width=168,
            height=36,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_RAISED,
            hover_color=BG_RAISED_HOVER,
            text_color=TEXT_PRIMARY,
            border_width=1,
            border_color=BORDER_STRONG,
            command=self.destroy,
        ).pack(side="left")

        ctk.CTkButton(
            btn_frame,
            text="Ano, smazat",
            width=168,
            height=36,
            corner_radius=RADIUS_CONTROL,
            fg_color=DANGER_BTN,
            hover_color=DANGER_BTN_HOVER,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._confirm,
        ).pack(side="right")

    def _confirm(self):
        self.destroy()
        self.on_confirm_callback()


class RegisterCustomerDialog(ctk.CTkToplevel):
    def __init__(self, parent, on_registered_callback):
        super().__init__(parent)
        self.parent = parent
        self.on_registered_callback = on_registered_callback
        self.scanned_chip_uid: str | None = None
        self._auto_close_job: str | None = None

        self.title("Registrace nového zákazníka")
        self.geometry("460x412")
        self.resizable(False, False)
        self.configure(fg_color=BG_PAGE)
        self.transient(parent)
        self.grab_set()

        self.parent.active_registration_dialog = self

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text="Registrace nového zákazníka",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=24, pady=(24, 12))

        self.chip_card = ctk.CTkFrame(
            self,
            fg_color=BG_CARD,
            corner_radius=RADIUS_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.chip_card.pack(fill="x", padx=24, pady=(0, 8))

        chip_row = ctk.CTkFrame(self.chip_card, fg_color="transparent")
        chip_row.pack(fill="x", padx=16, pady=12)

        self.chip_dot = create_status_dot(chip_row, color=WARNING, size=8)
        self.chip_dot.pack(side="left", padx=(0, 12))

        self.lbl_chip_status = ctk.CTkLabel(
            chip_row,
            text="Čeká na přiložení nového čipu",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=WARNING,
            anchor="w",
        )
        self.lbl_chip_status.pack(side="left", fill="x", expand=True)

        # Testovací tlačítko simulace čipu (pouze v testovací verzi)
        self.btn_sim_chip = ctk.CTkButton(
            self,
            text="Simulovat čip (UID_99999)",
            height=32,
            corner_radius=RADIUS_CONTROL,
            font=ctk.CTkFont(size=12),
            fg_color=BG_RAISED,
            hover_color=BG_RAISED_HOVER,
            text_color=TEXT_SECONDARY,
            border_width=1,
            border_color=BORDER_STRONG,
            command=lambda: self.on_chip_scanned("UID_99999"),
        )
        self.btn_sim_chip.pack(fill="x", padx=24, pady=(0, 12))

        ctk.CTkLabel(
            self,
            text="Jméno a příjmení studenta / zákazníka",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x", padx=24, pady=(0, 4))

        self.entry_name = ctk.CTkEntry(
            self,
            height=36,
            placeholder_text="Např. Jan Novák",
            **_entry_style(),
        )
        self.entry_name.pack(fill="x", padx=24, pady=(0, 8))
        bind_enter(self.entry_name, self._register_action)

        self.lbl_msg = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            wraplength=412,
        )
        self.lbl_msg.pack(fill="x", padx=24, pady=(4, 12))

        self.btn_register = ctk.CTkButton(
            self,
            text="Zaregistrovat zákazníka",
            fg_color=SUCCESS_BTN,
            hover_color=SUCCESS_BTN_HOVER,
            text_color=TEXT_ON_ACCENT,
            height=40,
            corner_radius=RADIUS_CONTROL,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._register_action,
        )
        self.btn_register.pack(fill="x", padx=24, pady=(0, 8))

        ctk.CTkButton(
            self,
            text="Zavřít",
            fg_color=BG_RAISED,
            hover_color=BG_RAISED_HOVER,
            text_color=TEXT_SECONDARY,
            border_width=1,
            border_color=BORDER_STRONG,
            height=36,
            corner_radius=RADIUS_CONTROL,
            command=self._on_close,
        ).pack(fill="x", padx=24, pady=(0, 20))

    def on_chip_scanned(self, chip_uid: str):
        """Voláno při přiložení čipu (nebo kliknutí na simulaci) během otevřeného registračního okna."""
        self.scanned_chip_uid = chip_uid
        existing_user = Database.get_user_by_chip(chip_uid)
        if existing_user:
            self.chip_dot.configure(fg_color=DANGER_TEXT)
            self.lbl_chip_status.configure(
                text=f"Čip {chip_uid} už patří uživateli {existing_user.get('name', 'zákazník')}",
                text_color=DANGER_TEXT,
            )
        else:
            self.chip_dot.configure(fg_color=SUCCESS)
            self.lbl_chip_status.configure(
                text=f"Čip načten: {chip_uid}",
                text_color=SUCCESS,
            )
        self.lbl_msg.configure(text="")
        self.entry_name.focus()

    def _register_action(self):
        if not self.scanned_chip_uid:
            self.lbl_msg.configure(text="Nejprve přiložte čip ke čtečce", text_color=DANGER_TEXT)
            return

        name = self.entry_name.get().strip()
        if not name:
            self.lbl_msg.configure(text="Zadejte jméno a příjmení zákazníka", text_color=DANGER_TEXT)
            return

        success = Database.update_user_balance(self.scanned_chip_uid, new_balance=0, name=name)
        if success:
            self.lbl_msg.configure(
                text=f"Registrace dokončena ({name}). Okno se zavře za 5 s",
                text_color=SUCCESS,
            )
            self.btn_register.configure(state="disabled")
            self.entry_name.configure(state="disabled")
            self.btn_sim_chip.configure(state="disabled")
            if self.on_registered_callback:
                self.on_registered_callback(self.scanned_chip_uid, name)
            self._auto_close_job = self.after(5000, self._on_close)
        else:
            self.lbl_msg.configure(text="Chyba při ukládání do databáze", text_color=DANGER_TEXT)

    def _on_close(self):
        if self._auto_close_job:
            try:
                self.after_cancel(self._auto_close_job)
            except Exception:
                pass
            self._auto_close_job = None
        self.parent.active_registration_dialog = None
        self.destroy()


class CategoryManagementDialog(ctk.CTkToplevel):
    def __init__(self, parent, on_categories_changed_callback):
        super().__init__(parent)
        self.parent = parent
        self.on_categories_changed_callback = on_categories_changed_callback

        self.title("Správa kategorií")
        self.geometry("460x480")
        self.resizable(False, False)
        self.configure(fg_color=BG_PAGE)
        self.transient(parent)
        self.grab_set()

        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text="Správa kategorií zboží",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=24, pady=(20, 12))

        add_frame = ctk.CTkFrame(self, fg_color="transparent")
        add_frame.pack(fill="x", padx=24, pady=(0, 8))

        self.entry_new_cat = ctk.CTkEntry(
            add_frame,
            placeholder_text="Název nové kategorie",
            height=36,
            **_entry_style(),
        )
        self.entry_new_cat.pack(side="left", fill="x", expand=True, padx=(0, 8))
        bind_enter(self.entry_new_cat, self._add_category)

        ctk.CTkButton(
            add_frame,
            text="Přidat",
            width=96,
            height=36,
            corner_radius=RADIUS_CONTROL,
            fg_color=SUCCESS_BTN,
            hover_color=SUCCESS_BTN_HOVER,
            text_color=TEXT_ON_ACCENT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._add_category,
        ).pack(side="left")

        self.lbl_info = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=12, weight="bold"), anchor="w")
        self.lbl_info.pack(fill="x", padx=24, pady=(0, 8))

        self.scroll_cats = ctk.CTkScrollableFrame(
            self,
            height=300,
            corner_radius=RADIUS_CARD,
            fg_color=BG_DEEPEST,
            border_width=1,
            border_color=BORDER_SUBTLE,
            scrollbar_button_color=BG_RAISED,
            scrollbar_button_hover_color=BG_RAISED_HOVER,
        )
        self.scroll_cats.pack(fill="both", expand=True, padx=24, pady=(0, 20))

        self._render_categories_list()

    def _render_categories_list(self):
        for w in self.scroll_cats.winfo_children():
            w.destroy()

        categories = Database.get_categories()
        if not categories:
            ctk.CTkLabel(
                self.scroll_cats,
                text="Žádné kategorie",
                text_color=TEXT_MUTED,
                font=ctk.CTkFont(size=13),
            ).pack(pady=32)
            return

        for cat in categories:
            row = ctk.CTkFrame(
                self.scroll_cats,
                fg_color=BG_CARD,
                corner_radius=RADIUS_CONTROL,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            row.pack(fill="x", pady=4, padx=4)

            ctk.CTkLabel(
                row,
                text=cat,
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).pack(side="left", padx=12, pady=8)

            ctk.CTkButton(
                row,
                text="Smazat",
                width=72,
                height=28,
                corner_radius=RADIUS_TAG,
                fg_color=DANGER_BTN,
                hover_color=DANGER_BTN_HOVER,
                text_color=TEXT_ON_ACCENT,
                command=lambda c=cat: self._delete_category(c),
            ).pack(side="right", padx=(4, 8), pady=6)

            ctk.CTkButton(
                row,
                text="Upravit",
                width=72,
                height=28,
                corner_radius=RADIUS_TAG,
                fg_color=ACCENT,
                hover_color=ACCENT_HOVER,
                text_color=TEXT_ON_ACCENT,
                command=lambda c=cat: self._open_rename_prompt(c),
            ).pack(side="right", padx=4, pady=6)

    def _add_category(self):
        new_name = self.entry_new_cat.get().strip()
        if not new_name:
            self.lbl_info.configure(text="Zadejte název kategorie", text_color=DANGER_TEXT)
            return

        success = Database.add_category(new_name)
        if success:
            self.entry_new_cat.delete(0, "end")
            self.lbl_info.configure(text=f"Kategorie „{new_name}“ přidána", text_color=SUCCESS)
            self._render_categories_list()
            self.on_categories_changed_callback()
        else:
            self.lbl_info.configure(text="Tato kategorie již existuje", text_color=DANGER_TEXT)

    def _delete_category(self, cat_name: str):
        ConfirmDeleteDialog(self, f"kategorii {cat_name}", lambda: self._confirm_delete(cat_name))

    def _confirm_delete(self, cat_name: str):
        Database.delete_category(cat_name)
        self.lbl_info.configure(text=f"Kategorie „{cat_name}“ smazána", text_color=SUCCESS)
        self._render_categories_list()
        self.on_categories_changed_callback()

    def _open_rename_prompt(self, old_name: str):
        dialog = ctk.CTkInputDialog(text=f"Nový název pro kategorii „{old_name}“:", title="Přejmenovat kategorii")
        new_name = dialog.get_input()
        if new_name and new_name.strip():
            new_name = new_name.strip()
            Database.rename_category(old_name, new_name)
            self.lbl_info.configure(text=f"Přejmenováno na „{new_name}“", text_color=SUCCESS)
            self._render_categories_list()
            self.on_categories_changed_callback()


class EditProductDialog(ctk.CTkToplevel):
    def __init__(self, parent, pid: str, product_data: dict, all_products: dict, on_save_callback):
        super().__init__(parent)
        self.pid = pid
        self.product_data = dict(product_data)
        self.all_products = all_products
        self.on_save_callback = on_save_callback
        self.selected_image_path: str | None = None
        self._preview_image: ctk.CTkImage | None = None

        self.title("Upravit produkt")
        self.geometry("460x536")
        self.resizable(False, False)
        self.configure(fg_color=BG_PAGE)
        self.transient(parent)
        self.grab_set()

        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self,
            text="Úprava produktu",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=24, pady=(20, 12))

        ctk.CTkLabel(self, text="Název produktu", text_color=TEXT_SECONDARY, anchor="w").pack(fill="x", padx=24, pady=(4, 4))
        self.entry_name = ctk.CTkEntry(self, height=36, **_entry_style())
        self.entry_name.insert(0, self.product_data.get("name", ""))
        self.entry_name.pack(fill="x", padx=24, pady=(0, 12))
        bind_enter(self.entry_name, self._save)

        ctk.CTkLabel(self, text="Cena (Kč)", text_color=TEXT_SECONDARY, anchor="w").pack(fill="x", padx=24, pady=(0, 4))
        self.entry_price = ctk.CTkEntry(self, height=36, **_entry_style())
        self.entry_price.insert(0, format_price_input(self.product_data.get("price", 0)))
        self.entry_price.pack(fill="x", padx=24, pady=(0, 12))
        bind_enter(self.entry_price, self._save)

        ctk.CTkLabel(self, text="Kategorie", text_color=TEXT_SECONDARY, anchor="w").pack(fill="x", padx=24, pady=(0, 4))
        cat_frame = ctk.CTkFrame(self, fg_color="transparent")
        cat_frame.pack(fill="x", padx=24, pady=(0, 12))

        self.categories_list = Database.get_categories()
        current_cat = self.product_data.get("category", self.categories_list[0] if self.categories_list else "Slané")
        if current_cat not in self.categories_list:
            self.categories_list.append(current_cat)

        self.category_opt = ctk.CTkOptionMenu(
            cat_frame,
            values=self.categories_list + [MANAGE_CATEGORIES_OPTION],
            command=self._on_category_select,
            width=260,
            height=36,
            **_option_menu_style(),
        )
        self.category_opt.set(current_cat)
        self.category_opt.pack(side="left")

        ctk.CTkLabel(self, text="Fotka produktu (volitelná)", text_color=TEXT_SECONDARY, anchor="w").pack(fill="x", padx=24, pady=(0, 4))
        photo_frame = ctk.CTkFrame(
            self,
            fg_color=BG_CARD,
            corner_radius=RADIUS_CONTROL,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        photo_frame.pack(fill="x", padx=24, pady=(0, 12))

        self.preview_lbl = ctk.CTkLabel(photo_frame, text="", width=52, height=52)
        self.preview_lbl.pack(side="left", padx=12, pady=8)
        self._update_preview()

        ctk.CTkButton(
            photo_frame,
            text="Vybrat novou fotku",
            height=36,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_RAISED,
            text_color=TEXT_PRIMARY,
            hover_color=BG_RAISED_HOVER,
            border_width=1,
            border_color=BORDER_STRONG,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._pick_photo,
        ).pack(side="left", fill="x", expand=True, padx=(0, 12), pady=12)

        self.lbl_info = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=12, weight="bold"), anchor="w")
        self.lbl_info.pack(fill="x", padx=24, pady=(0, 8))

        ctk.CTkButton(
            self,
            text="Uložit změny",
            fg_color=SUCCESS_BTN,
            hover_color=SUCCESS_BTN_HOVER,
            text_color=TEXT_ON_ACCENT,
            height=40,
            corner_radius=RADIUS_CONTROL,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._save,
        ).pack(fill="x", padx=24, pady=(4, 20))

    def _on_category_select(self, choice: str):
        if choice == MANAGE_CATEGORIES_OPTION:
            CategoryManagementDialog(self, self._refresh_categories_in_dialog)

    def _refresh_categories_in_dialog(self):
        self.categories_list = Database.get_categories()
        cur = self.product_data.get("category", self.categories_list[0] if self.categories_list else "Slané")
        if cur not in self.categories_list and self.categories_list:
            cur = self.categories_list[0]
        self.category_opt.configure(values=self.categories_list + [MANAGE_CATEGORIES_OPTION])
        self.category_opt.set(cur)

    def _update_preview(self):
        ctk_img = load_ctk_image(self.product_data, (48, 48))
        if ctk_img:
            self._preview_image = ctk_img
            self.preview_lbl.configure(image=ctk_img, text="")
        else:
            self._preview_image = None
            self.preview_lbl.configure(image=None, text="Bez fotky", font=ctk.CTkFont(size=11), text_color=TEXT_MUTED)

    def _pick_photo(self):
        f = filedialog.askopenfilename(
            title="Vyberte obrázek produktu",
            filetypes=[("Obrázky", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if f:
            self.selected_image_path = f
            self.lbl_info.configure(text=f"Vybráno: {os.path.basename(f)}", text_color=ACCENT_TEXT)
            try:
                with Image.open(f) as opened:
                    pil_img = opened.convert("RGBA")
                new_ctk = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(48, 48))
                self._preview_image = new_ctk
                self.preview_lbl.configure(image=new_ctk, text="")
            except Exception:
                pass

    def _save(self):
        new_name = self.entry_name.get().strip()
        new_price_str = self.entry_price.get().strip()

        if not new_name or not new_price_str:
            self.lbl_info.configure(text="Vyplňte název i cenu", text_color=DANGER_TEXT)
            return

        final_cat = self.category_opt.get()
        if not final_cat or final_cat == MANAGE_CATEGORIES_OPTION:
            self.lbl_info.configure(text="Vyberte platnou kategorii", text_color=DANGER_TEXT)
            return

        for other_id, other_prod in self.all_products.items():
            if other_id != self.pid:
                if other_prod.get("name", "").strip().lower() == new_name.lower():
                    self.lbl_info.configure(text="Produkt s tímto názvem již existuje", text_color=DANGER_TEXT)
                    return

        try:
            new_price = parse_price(new_price_str)
            if new_price < 0:
                self.lbl_info.configure(text="Cena nemůže být záporná", text_color=DANGER_TEXT)
                return
        except ValueError:
            self.lbl_info.configure(text="Cena musí být platné číslo", text_color=DANGER_TEXT)
            return

        self.product_data["name"] = new_name
        self.product_data["price"] = new_price
        self.product_data["category"] = final_cat

        old_image_rel = self.product_data.get("image_path")
        old_image_full = os.path.join(BASE_DIR, old_image_rel) if old_image_rel else None

        # 1. Vybrána nová fotka
        if self.selected_image_path:
            img_path, img_b64 = process_and_save_product_image(self.selected_image_path, new_name)
            self.product_data["image_path"] = img_path
            self.product_data["image_base64"] = img_b64

            new_image_full = os.path.join(BASE_DIR, img_path)
            if old_image_full and os.path.exists(old_image_full):
                if os.path.abspath(old_image_full) != os.path.abspath(new_image_full):
                    try:
                        os.remove(old_image_full)
                    except Exception:
                        pass

        # 2. Fotka se nemění, ale změnil se název produktu -> přejmenovat soubor
        elif self.product_data.get("image_base64") and old_image_full and os.path.exists(old_image_full):
            safe_fn = sanitize_filename(new_name)
            new_rel = f"product_images/{safe_fn}.png"
            new_full = os.path.join(BASE_DIR, new_rel)

            if os.path.abspath(old_image_full) != os.path.abspath(new_full):
                try:
                    os.rename(old_image_full, new_full)
                except Exception:
                    pass
            self.product_data["image_path"] = new_rel

        self.on_save_callback(self.pid, self.product_data)
        self.destroy()


class CashierApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("[TESTOVACÍ] Školní kantýna – Rozhraní pokladny")
        self.geometry("1240x780")
        self.minsize(1060, 680)
        self.configure(fg_color=BG_DEEPEST)

        self.current_user: dict | None = None
        self.products: dict = {}
        self.categories_list: list[str] = []
        self.orders: dict = {}
        self.new_product_image_path: str | None = None
        self._image_cache: dict[str, ctk.CTkImage] = {}
        self._orders_badge_img: ctk.CTkImage | None = None
        self._sync_stop_event: threading.Event | None = None
        self._stock_notif_job: str | None = None
        self.active_registration_dialog: RegisterCustomerDialog | None = None

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_login_screen()

    def _on_close(self):
        if self._sync_stop_event:
            self._sync_stop_event.set()
        if self._stock_notif_job:
            try:
                self.after_cancel(self._stock_notif_job)
            except Exception:
                pass
        self.destroy()

    # --- PŘIHLAŠOVACÍ OBRAZOVKA (LOGIN) ---
    def _build_login_screen(self):
        self.login_container = ctk.CTkFrame(self, fg_color="transparent")
        self.login_container.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            self.login_container,
            width=400,
            corner_radius=RADIUS_PANEL,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            card,
            text="Přihlášení obsluhy",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(pady=(32, 4))

        ctk.CTkLabel(
            card,
            text="Školní kantýna – rozhraní pokladny",
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=13),
        ).pack(pady=(0, 24))

        ctk.CTkLabel(
            card,
            text="Uživatelské jméno",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x", padx=32, pady=(0, 4))

        self.login_username = ctk.CTkEntry(
            card,
            width=336,
            height=40,
            placeholder_text="Uživatelské jméno",
            **_entry_style(),
        )
        self.login_username.pack(padx=32, pady=(0, 12))
        self.login_username.focus()

        ctk.CTkLabel(
            card,
            text="Heslo",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x", padx=32, pady=(0, 4))

        self.login_password = ctk.CTkEntry(
            card,
            width=336,
            height=40,
            show="•",
            placeholder_text="Heslo",
            **_entry_style(),
        )
        self.login_password.pack(padx=32, pady=(0, 12))

        bind_enter(self.login_username, self._attempt_login)
        bind_enter(self.login_password, self._attempt_login)

        self.login_status = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=13, weight="bold"))
        self.login_status.pack(pady=(0, 12))

        ctk.CTkButton(
            card,
            text="Přihlásit se do pokladny",
            width=336,
            height=44,
            corner_radius=RADIUS_CONTROL,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=TEXT_ON_ACCENT,
            command=self._attempt_login,
        ).pack(padx=32, pady=(0, 32))

    def _attempt_login(self):
        username = self.login_username.get().strip()
        password = self.login_password.get().strip()

        if not username or not password:
            self.login_status.configure(text="Zadejte uživatelské jméno i heslo", text_color=DANGER_TEXT)
            return

        self.login_status.configure(text="Ověřování údajů", text_color=TEXT_SECONDARY)
        self.update_idletasks()

        user_data = Database.verify_cashier_login(username, password)
        if user_data:
            user_data["username"] = username
            self.current_user = user_data
            self.login_container.destroy()
            self._build_main_app()
        else:
            self.login_status.configure(text="Neplatné uživatelské jméno nebo heslo", text_color=DANGER_TEXT)

    def _logout(self):
        if self._sync_stop_event:
            self._sync_stop_event.set()
            self._sync_stop_event = None
        if self._stock_notif_job:
            try:
                self.after_cancel(self._stock_notif_job)
            except Exception:
                pass
            self._stock_notif_job = None
        if self.active_registration_dialog and self.active_registration_dialog.winfo_exists():
            self.active_registration_dialog._on_close()
        self.main_container.destroy()
        self.current_user = None
        self._build_login_screen()

    # --- HLAVNÍ APLIKACE (PO PŘIHLÁŠENÍ) ---
    def _build_main_app(self):
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True)

        header_bar = ctk.CTkFrame(self.main_container, height=44, fg_color="transparent")
        header_bar.pack(fill="x", padx=16, pady=(12, 4))

        user_wrap = ctk.CTkFrame(header_bar, fg_color="transparent")
        user_wrap.pack(side="left", padx=4)

        create_status_dot(user_wrap, color=SUCCESS, size=8).pack(side="left", padx=(0, 8))

        user_name = self.current_user.get("name", "Pokladní")
        user_role = self.current_user.get("role", "obsluha")
        ctk.CTkLabel(
            user_wrap,
            text=f"{user_name} ({user_role})",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkButton(
            header_bar,
            text="Odhlásit se",
            width=96,
            height=32,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_RAISED,
            hover_color=DANGER_SURFACE_HOVER,
            text_color=TEXT_SECONDARY,
            border_width=1,
            border_color=BORDER_STRONG,
            command=self._logout,
        ).pack(side="right", padx=4)

        self.tabview = ctk.CTkTabview(
            self.main_container,
            corner_radius=RADIUS_PANEL,
            fg_color=BG_PAGE,
            border_width=1,
            border_color=BORDER_SUBTLE,
            segmented_button_fg_color=BG_DEEPEST,
            segmented_button_selected_color=ACCENT_DEEP,
            segmented_button_selected_hover_color=ACCENT_DEEP_HOVER,
            segmented_button_unselected_color=BG_CARD,
            segmented_button_unselected_hover_color=BG_RAISED,
            text_color=TEXT_PRIMARY,
            command=self._on_tab_change,
        )
        self.tabview.pack(fill="both", expand=True, padx=16, pady=(4, 16))

        self.tab_orders = self.tabview.add("Živé objednávky")
        self.tab_credit = self.tabview.add("Dobíjení kreditu a Registrace")
        self.tab_stock = self.tabview.add("Správa zboží a Sklad")
        self.tab_stats = self.tabview.add("Statistiky a Historie")

        self.categories_list = Database.get_categories()

        self._build_orders_tab()
        self._build_credit_tab()
        self._build_stock_tab()
        self._build_stats_tab()

        self._refresh_all_data()
        self._start_background_sync()

    def _on_tab_change(self):
        selected_tab = self.tabview.get()
        if "Statistiky" in selected_tab:
            self.products = Database.get_products()
            self.categories_list = Database.get_categories()
            self._refresh_stats_filter_options()
            self._apply_stats_filter()
        elif "Sklad" in selected_tab:
            self.products = Database.get_products()
            self._render_stock_list()
        elif "Živé objednávky" in selected_tab:
            self.orders = Database.get_active_orders()
            self._render_orders()

    # --- 1. ZÁLOŽKA: ŽIVÉ OBJEDNÁVKY ---
    def _build_orders_tab(self):
        top = ctk.CTkFrame(self.tab_orders, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(12, 12))

        ctk.CTkLabel(
            top,
            text="Aktivní objednávky čekající na výdej",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        self.badge_circle = ctk.CTkLabel(
            top,
            text="",
            width=32,
            height=24,
            corner_radius=12,
            fg_color=DANGER_BTN,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=12, weight="bold"),
        )

        self.orders_scroll = ctk.CTkScrollableFrame(
            self.tab_orders,
            corner_radius=RADIUS_CARD,
            fg_color=BG_DEEPEST,
            border_width=1,
            border_color=BORDER_SUBTLE,
            scrollbar_button_color=BG_RAISED,
            scrollbar_button_hover_color=BG_RAISED_HOVER,
        )
        self.orders_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _render_orders(self):
        for widget in self.orders_scroll.winfo_children():
            widget.destroy()

        count = len(self.orders)

        if count > 0:
            self.badge_circle.configure(text=str(count))
            self.badge_circle.pack(side="left", padx=12)
        else:
            self.badge_circle.pack_forget()

        try:
            tab_buttons = self.tabview._segmented_button._buttons_dict
            tab_btn = None
            for name, btn in tab_buttons.items():
                if "Živé objednávky" in name:
                    tab_btn = btn
                    break

            if tab_btn:
                if count > 0:
                    self._orders_badge_img = create_badge_image(count, diameter=18)
                    tab_btn.configure(text="Živé objednávky  ", image=self._orders_badge_img, compound="right")
                else:
                    self._orders_badge_img = None
                    tab_btn.configure(text="Živé objednávky", image=None)
        except Exception:
            pass

        if not self.orders:
            ctk.CTkLabel(
                self.orders_scroll,
                text="Žádné čekající objednávky",
                text_color=TEXT_MUTED,
                font=ctk.CTkFont(size=14),
            ).pack(pady=48)
            return

        for order_id, order in self.orders.items():
            card = ctk.CTkFrame(
                self.orders_scroll,
                fg_color=BG_CARD,
                corner_radius=RADIUS_CARD,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            card.pack(fill="x", pady=4, padx=4)

            left_info = ctk.CTkFrame(card, fg_color="transparent")
            left_info.pack(side="left", fill="x", expand=True, padx=16, pady=12)

            short_id = order_id[-5:]
            ord_total_str = format_price(order.get("total", 0))

            title_row = ctk.CTkFrame(left_info, fg_color="transparent")
            title_row.pack(fill="x")

            ctk.CTkLabel(
                title_row,
                text=f"Objednávka #{short_id} – {order.get('student', 'Student')}",
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).pack(side="left")

            ctk.CTkLabel(
                title_row,
                text=ord_total_str,
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=ACCENT_TEXT,
                anchor="w",
            ).pack(side="left", padx=(12, 0))

            ctk.CTkLabel(
                left_info,
                text=order.get("items", ""),
                font=ctk.CTkFont(size=13),
                text_color=TEXT_SECONDARY,
                anchor="w",
            ).pack(anchor="w", pady=(4, 0))

            ctk.CTkButton(
                card,
                text="Vydat / Dokončit",
                height=36,
                width=144,
                corner_radius=RADIUS_CONTROL,
                fg_color=SUCCESS_BTN,
                hover_color=SUCCESS_BTN_HOVER,
                text_color=TEXT_ON_ACCENT,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda o_id=order_id: self._complete_order_action(o_id),
            ).pack(side="right", padx=16, pady=12)

    def _complete_order_action(self, order_id: str):
        cashier_name = self.current_user.get("username", "obsluha") if self.current_user else "obsluha"
        Database.complete_order(order_id, cashier_user=cashier_name)
        if order_id in self.orders:
            del self.orders[order_id]
        self._render_orders()

    # --- 2. ZÁLOŽKA: DOBÍJENÍ KREDITU ---
    def _build_credit_tab(self):
        box = ctk.CTkFrame(
            self.tab_credit,
            corner_radius=RADIUS_PANEL,
            width=480,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        box.pack(pady=24)

        ctk.CTkLabel(
            box,
            text="Dobití kreditu na čip",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(padx=32, pady=(24, 16))

        self.chip_entry = ctk.CTkEntry(
            box,
            placeholder_text="Přiložte čip nebo zadejte UID",
            width=400,
            height=40,
            **_entry_style(),
        )
        self.chip_entry.pack(padx=32, pady=(0, 8))
        bind_enter(self.chip_entry, self._check_chip_info)

        self.sim_chip_btn = ctk.CTkButton(
            box,
            text="Simulovat čip (UID_12345)",
            width=400,
            height=32,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_RAISED,
            hover_color=BG_RAISED_HOVER,
            text_color=TEXT_SECONDARY,
            border_width=1,
            border_color=BORDER_STRONG,
            font=ctk.CTkFont(size=12),
            command=self._sim_chip_action,
        )
        self.sim_chip_btn.pack(padx=32, pady=(0, 8))

        chip_status_row = ctk.CTkFrame(box, fg_color="transparent")
        chip_status_row.pack(fill="x", padx=32, pady=(0, 12))

        self.credit_chip_dot = create_status_dot(chip_status_row, color=TEXT_MUTED, size=8)
        self.credit_chip_dot.pack(side="left", padx=(0, 8))

        self.chip_info_label = ctk.CTkLabel(
            chip_status_row,
            text="Čeká na přiložení čipu",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
            anchor="w",
        )
        self.chip_info_label.pack(side="left", fill="x", expand=True)

        self.amount_entry = ctk.CTkEntry(
            box,
            placeholder_text="Částka k dobití (Kč)",
            width=400,
            height=40,
            **_entry_style(),
        )
        self.amount_entry.pack(padx=32, pady=(0, 8))
        bind_enter(self.amount_entry, self._add_credit_action)

        quick_frame = ctk.CTkFrame(box, fg_color="transparent")
        quick_frame.pack(pady=(0, 16))

        for amt in [50, 100, 200, 500]:
            ctk.CTkButton(
                quick_frame,
                text=f"+{amt} Kč",
                width=92,
                height=32,
                corner_radius=RADIUS_CONTROL,
                fg_color=BG_RAISED,
                hover_color=BG_RAISED_HOVER,
                text_color=TEXT_PRIMARY,
                border_width=1,
                border_color=BORDER_STRONG,
                font=ctk.CTkFont(size=13),
                command=lambda a=amt: self._set_amount(a),
            ).pack(side="left", padx=4)

        ctk.CTkButton(
            box,
            text="Připsat kredit hotově",
            width=400,
            height=44,
            corner_radius=RADIUS_CONTROL,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=TEXT_ON_ACCENT,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._add_credit_action,
        ).pack(padx=32, pady=(0, 12))

        self.credit_status = ctk.CTkLabel(box, text="", font=ctk.CTkFont(size=13, weight="bold"))
        self.credit_status.pack(padx=32, pady=(0, 12))

        ctk.CTkButton(
            box,
            text="+ Zaregistrovat nového zákazníka",
            width=400,
            height=36,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_RAISED,
            hover_color=BG_RAISED_HOVER,
            text_color=TEXT_PRIMARY,
            border_width=1,
            border_color=BORDER_STRONG,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._open_register_customer_dialog,
        ).pack(padx=32, pady=(0, 24))

    def _open_register_customer_dialog(self):
        RegisterCustomerDialog(self, on_registered_callback=self._on_customer_registered)

    def _on_customer_registered(self, chip_uid: str, student_name: str):
        self.chip_entry.delete(0, "end")
        self.chip_entry.insert(0, chip_uid)
        self._check_chip_info()

    def _sim_chip_action(self):
        if self.active_registration_dialog and self.active_registration_dialog.winfo_exists():
            self.active_registration_dialog.on_chip_scanned("UID_12345")
            return
        self.chip_entry.delete(0, "end")
        self.chip_entry.insert(0, "UID_12345")
        self._check_chip_info()

    def _set_amount(self, amt: int):
        self.amount_entry.delete(0, "end")
        self.amount_entry.insert(0, str(amt))

    def _check_chip_info(self):
        chip = self.chip_entry.get().strip()
        if not chip:
            self.credit_chip_dot.configure(fg_color=TEXT_MUTED)
            self.chip_info_label.configure(text="Čeká na přiložení čipu", text_color=TEXT_SECONDARY)
            return
        user = Database.get_user_by_chip(chip)
        if user:
            self.credit_chip_dot.configure(fg_color=SUCCESS)
            self.chip_info_label.configure(
                text=f"Zákazník: {user.get('name')}  |  Zůstatek: {format_price(user.get('balance', 0))}",
                text_color=SUCCESS,
            )
        else:
            self.credit_chip_dot.configure(fg_color=DANGER_TEXT)
            self.chip_info_label.configure(
                text="Zákazník není registrován (použijte tlačítko níže)",
                text_color=DANGER_TEXT,
            )

    def _add_credit_action(self):
        chip = self.chip_entry.get().strip()
        amt_str = self.amount_entry.get().strip()

        if not chip or not amt_str:
            self.credit_status.configure(text="Vyplňte čip i částku", text_color=DANGER_TEXT)
            return

        try:
            amt = int(amt_str)
        except ValueError:
            self.credit_status.configure(text="Částka musí být celé číslo", text_color=DANGER_TEXT)
            return

        user = Database.get_user_by_chip(chip)
        if not user:
            self.credit_status.configure(
                text="Tento čip není registrován. Nejprve zákazníka zaregistrujte",
                text_color=DANGER_TEXT,
            )
            return

        student_name = user.get("name", "Student")
        old_balance = float(user.get("balance", 0))
        new_balance = round(old_balance + amt, 2)
        cashier_name = self.current_user.get("username", "admin") if self.current_user else "admin"
        Database.update_user_balance(chip, new_balance, name=student_name)
        Database.log_credit_topup(chip, student_name, amt, cashier_user=cashier_name)

        self.credit_status.configure(
            text=f"Připsáno {format_price(amt)}  |  Nový zůstatek: {format_price(new_balance)}",
            text_color=SUCCESS,
        )
        self.amount_entry.delete(0, "end")
        self._check_chip_info()

    # --- 3. ZÁLOŽKA: SPRÁVA ZBOŽÍ & SKLAD ---
    def _build_stock_tab(self):
        top_frame = ctk.CTkFrame(
            self.tab_stock,
            corner_radius=RADIUS_CARD,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        top_frame.pack(fill="x", padx=12, pady=(12, 8))

        row1 = ctk.CTkFrame(top_frame, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=12)

        ctk.CTkLabel(
            row1,
            text="Nová položka",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 12))

        self.prod_name = ctk.CTkEntry(row1, placeholder_text="Název produktu", width=180, height=36, **_entry_style())
        self.prod_name.pack(side="left", padx=4)
        bind_enter(self.prod_name, self._add_product)

        self.prod_price = ctk.CTkEntry(row1, placeholder_text="Cena (Kč)", width=88, height=36, **_entry_style())
        self.prod_price.pack(side="left", padx=4)
        bind_enter(self.prod_price, self._add_product)

        self.prod_stock = ctk.CTkEntry(row1, placeholder_text="Skladem (ks)", width=96, height=36, **_entry_style())
        self.prod_stock.pack(side="left", padx=4)
        bind_enter(self.prod_stock, self._add_product)

        default_cat = self.categories_list[0] if self.categories_list else "Slané"
        self.stock_cat_opt = ctk.CTkOptionMenu(
            row1,
            values=self.categories_list + [MANAGE_CATEGORIES_OPTION],
            command=self._on_new_product_cat_select,
            width=168,
            height=36,
            **_option_menu_style(),
        )
        self.stock_cat_opt.set(default_cat)
        self.stock_cat_opt.pack(side="left", padx=4)

        self.btn_pick_img = ctk.CTkButton(
            row1,
            text="Vybrat fotku",
            height=36,
            width=112,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_RAISED,
            text_color=TEXT_PRIMARY,
            hover_color=BG_RAISED_HOVER,
            border_width=1,
            border_color=BORDER_STRONG,
            font=ctk.CTkFont(size=13),
            command=self._pick_new_product_image,
        )
        self.btn_pick_img.pack(side="left", padx=4)

        ctk.CTkButton(
            row1,
            text="Přidat produkt",
            height=36,
            width=120,
            corner_radius=RADIUS_CONTROL,
            fg_color=SUCCESS_BTN,
            hover_color=SUCCESS_BTN_HOVER,
            text_color=TEXT_ON_ACCENT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._add_product,
        ).pack(side="left", padx=(4, 0))

        self.stock_notification = ctk.CTkLabel(
            self.tab_stock,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        )
        self.stock_notification.pack(fill="x", padx=16, pady=(0, 4))

        self.stock_scroll = ctk.CTkScrollableFrame(
            self.tab_stock,
            corner_radius=RADIUS_CARD,
            fg_color=BG_DEEPEST,
            border_width=1,
            border_color=BORDER_SUBTLE,
            scrollbar_button_color=BG_RAISED,
            scrollbar_button_hover_color=BG_RAISED_HOVER,
        )
        self.stock_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _on_new_product_cat_select(self, choice: str):
        if choice == MANAGE_CATEGORIES_OPTION:
            CategoryManagementDialog(self, self._refresh_categories_in_cashier)

    def _refresh_categories_in_cashier(self):
        self.categories_list = Database.get_categories()
        default_cat = self.categories_list[0] if self.categories_list else "Slané"
        self.stock_cat_opt.configure(values=self.categories_list + [MANAGE_CATEGORIES_OPTION])
        self.stock_cat_opt.set(default_cat)
        self.products = Database.get_products()
        self._render_stock_list()

    def _pick_new_product_image(self):
        f = filedialog.askopenfilename(
            title="Vyberte fotku produktu (1:1)",
            filetypes=[("Obrázky", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if f:
            self.new_product_image_path = f
            short_name = os.path.basename(f)
            label_name = f"{short_name[:12]}…" if len(short_name) > 12 else short_name
            self.btn_pick_img.configure(text=label_name, border_color=SUCCESS, text_color=SUCCESS)

    def _show_stock_notification(self, msg: str, color: str = DANGER_TEXT, duration_ms: int = 4000):
        if self._stock_notif_job:
            try:
                self.after_cancel(self._stock_notif_job)
            except Exception:
                pass
            self._stock_notif_job = None
        self.stock_notification.configure(text=msg, text_color=color)
        self._stock_notif_job = self.after(duration_ms, self._clear_stock_notification)

    def _clear_stock_notification(self):
        self._stock_notif_job = None
        if hasattr(self, "stock_notification") and self.stock_notification.winfo_exists():
            self.stock_notification.configure(text="")

    def _render_stock_list(self):
        for w in self.stock_scroll.winfo_children():
            w.destroy()
        self._image_cache.clear()

        for pid, item in self.products.items():
            row_frame = ctk.CTkFrame(
                self.stock_scroll,
                fg_color=BG_CARD,
                corner_radius=RADIUS_CONTROL,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            row_frame.pack(fill="x", pady=3, padx=4)

            ctk_img = load_ctk_image(item, (34, 34))
            if ctk_img:
                self._image_cache[pid] = ctk_img
                img_lbl = ctk.CTkLabel(row_frame, text="", image=ctk_img, width=38)
            else:
                img_lbl = ctk.CTkLabel(
                    row_frame,
                    text="Foto",
                    font=ctk.CTkFont(size=11),
                    text_color=TEXT_MUTED,
                    width=38,
                )
            img_lbl.pack(side="left", padx=(10, 6), pady=5)

            ctk.CTkLabel(
                row_frame,
                text=item.get("name", ""),
                width=180,
                anchor="w",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=TEXT_PRIMARY,
            ).pack(side="left", padx=4, pady=5)

            cat_text = item.get("category", "Slané")
            ctk.CTkLabel(
                row_frame,
                text=cat_text,
                width=88,
                height=24,
                fg_color=BG_RAISED,
                corner_radius=RADIUS_TAG,
                text_color=SUCCESS,
                font=ctk.CTkFont(size=12),
            ).pack(side="left", padx=8)

            ctk.CTkLabel(
                row_frame,
                text=format_price(item.get("price", 0)),
                width=80,
                anchor="e",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=ACCENT_TEXT,
            ).pack(side="left", padx=8)

            stock = item.get("stock", 0)
            stock_frame = ctk.CTkFrame(row_frame, fg_color="transparent", width=116, height=28)
            stock_frame.pack(side="left", padx=8)
            stock_frame.pack_propagate(False)

            if stock <= 0:
                warn_text = "Vyprodáno"
                warn_color = DANGER_TEXT
            elif stock <= 5:
                warn_text = f"Pozor: {stock} ks"
                warn_color = DANGER_TEXT
            else:
                warn_text = f"Sklad: {stock} ks"
                warn_color = TEXT_SECONDARY

            create_status_dot(stock_frame, color=warn_color, size=6).pack(side="left", padx=(0, 6))
            ctk.CTkLabel(
                stock_frame,
                text=warn_text,
                font=ctk.CTkFont(size=13, weight="bold" if stock <= 5 else "normal"),
                text_color=warn_color,
                anchor="w",
            ).pack(side="left")

            ctk.CTkButton(
                row_frame,
                text="-1",
                width=36,
                height=32,
                corner_radius=RADIUS_TAG,
                fg_color=BG_RAISED,
                hover_color=BG_RAISED_HOVER,
                text_color=TEXT_PRIMARY,
                border_width=1,
                border_color=BORDER_STRONG,
                command=lambda p_id=pid: self._adjust_stock(p_id, -1),
            ).pack(side="left", padx=2)

            ctk.CTkButton(
                row_frame,
                text="+1",
                width=36,
                height=32,
                corner_radius=RADIUS_TAG,
                fg_color=BG_RAISED,
                hover_color=BG_RAISED_HOVER,
                text_color=TEXT_PRIMARY,
                border_width=1,
                border_color=BORDER_STRONG,
                command=lambda p_id=pid: self._adjust_stock(p_id, 1),
            ).pack(side="left", padx=2)

            custom_entry = ctk.CTkEntry(row_frame, width=56, height=32, placeholder_text="±ks", **_entry_style())
            custom_entry.pack(side="left", padx=4)
            bind_enter(custom_entry, lambda p_id=pid, ent=custom_entry: self._apply_custom_stock(p_id, ent))

            ctk.CTkButton(
                row_frame,
                text="Použít",
                width=56,
                height=32,
                corner_radius=RADIUS_TAG,
                fg_color=BG_RAISED,
                hover_color=BG_RAISED_HOVER,
                text_color=TEXT_PRIMARY,
                border_width=1,
                border_color=BORDER_STRONG,
                command=lambda p_id=pid, ent=custom_entry: self._apply_custom_stock(p_id, ent),
            ).pack(side="left", padx=2)

            actions_frame = ctk.CTkFrame(row_frame, fg_color="transparent")
            actions_frame.pack(side="right", padx=12)

            ctk.CTkButton(
                actions_frame,
                text="Smazat",
                width=72,
                height=32,
                corner_radius=RADIUS_TAG,
                fg_color=DANGER_BTN,
                hover_color=DANGER_BTN_HOVER,
                text_color=TEXT_ON_ACCENT,
                command=lambda p_id=pid: self._confirm_delete_product(p_id),
            ).pack(side="right", padx=(4, 0))

            ctk.CTkButton(
                actions_frame,
                text="Upravit",
                width=72,
                height=32,
                corner_radius=RADIUS_TAG,
                fg_color=ACCENT,
                hover_color=ACCENT_HOVER,
                text_color=TEXT_ON_ACCENT,
                command=lambda p_id=pid: self._open_edit_dialog(p_id),
            ).pack(side="right", padx=(0, 4))

    def _adjust_stock(self, pid: str, delta: int):
        cur_stock = self.products[pid].get("stock", 0)
        target_stock = cur_stock + delta

        if target_stock < 0:
            self._show_stock_notification("Skladové zásoby nemohou jít do mínusu")
            return

        self.products[pid]["stock"] = target_stock
        Database.update_stock(pid, target_stock)

        if delta > 0:
            cashier_name = self.current_user.get("username", "admin") if self.current_user else "admin"
            Database.log_stock_replenishment(self.products[pid].get("name", "Neznámý"), delta, cashier_user=cashier_name)

        self._render_stock_list()

    def _apply_custom_stock(self, pid: str, entry_widget):
        val_str = entry_widget.get().strip()
        if not val_str:
            return

        try:
            delta = int(val_str)
        except ValueError:
            self._show_stock_notification("Zadejte platné celé číslo (např. 10 nebo -5)")
            return

        cur_stock = self.products[pid].get("stock", 0)
        target_stock = cur_stock + delta

        if target_stock < 0:
            self._show_stock_notification("Skladové zásoby nemohou jít do mínusu")
            return

        self.products[pid]["stock"] = target_stock
        Database.update_stock(pid, target_stock)

        if delta > 0:
            cashier_name = self.current_user.get("username", "admin") if self.current_user else "admin"
            Database.log_stock_replenishment(self.products[pid].get("name", "Neznámý"), delta, cashier_user=cashier_name)

        entry_widget.delete(0, "end")
        self._render_stock_list()

    def _open_edit_dialog(self, pid: str):
        EditProductDialog(self, pid, self.products[pid], self.products, self._on_product_edited)

    def _on_product_edited(self, pid: str, updated_data: dict):
        self.products[pid] = updated_data
        Database.save_product(pid, updated_data)
        self._render_stock_list()

    def _confirm_delete_product(self, pid: str):
        prod = self.products.get(pid, {})
        prod_name = prod.get("name", "tento produkt")
        ConfirmDeleteDialog(self, prod_name, lambda: self._execute_delete_product(pid))

    def _execute_delete_product(self, pid: str):
        prod = self.products.get(pid, {})
        local_rel = prod.get("image_path")
        if local_rel:
            full_p = os.path.join(BASE_DIR, local_rel)
            if os.path.exists(full_p):
                try:
                    os.remove(full_p)
                except Exception:
                    pass

        Database.delete_product(pid)
        if pid in self.products:
            del self.products[pid]

        self._render_stock_list()
        self._show_stock_notification("Produkt byl smazán", color=SUCCESS, duration_ms=3000)

    def _add_product(self):
        name = self.prod_name.get().strip()
        price_str = self.prod_price.get().strip()
        stock_str = self.prod_stock.get().strip()

        if not name or not price_str or not stock_str:
            self._show_stock_notification("Vyplňte název, cenu i počáteční stav skladu")
            return

        for existing_prod in self.products.values():
            if existing_prod.get("name", "").strip().lower() == name.lower():
                self._show_stock_notification(f"Produkt „{name}“ již existuje")
                return

        try:
            price = parse_price(price_str)
            if price < 0:
                self._show_stock_notification("Cena nemůže být záporná")
                return
        except ValueError:
            self._show_stock_notification("Cena musí být platné číslo")
            return

        try:
            stock = int(stock_str)
            if stock < 0:
                self._show_stock_notification("Skladové zásoby nemohou být záporné")
                return
        except ValueError:
            self._show_stock_notification("Skladové zásoby musí být celé číslo")
            return

        final_cat = self.stock_cat_opt.get()
        if not final_cat or final_cat == MANAGE_CATEGORIES_OPTION:
            self._show_stock_notification("Vyberte platnou kategorii produktu")
            return

        safe_slug = sanitize_filename(name)
        pid = f"prod_{safe_slug}_{int(time.time())}"
        data = {
            "name": name,
            "price": price,
            "stock": stock,
            "category": final_cat,
        }

        if self.new_product_image_path:
            img_path, img_b64 = process_and_save_product_image(self.new_product_image_path, name)
            data["image_path"] = img_path
            data["image_base64"] = img_b64
            self.new_product_image_path = None
            self.btn_pick_img.configure(text="Vybrat fotku", border_color=BORDER_STRONG, text_color=TEXT_PRIMARY)

        Database.save_product(pid, data)
        self.products[pid] = data

        if stock > 0:
            cashier_name = self.current_user.get("username", "admin") if self.current_user else "admin"
            Database.log_stock_replenishment(name, stock, cashier_user=cashier_name)

        self.prod_name.delete(0, "end")
        self.prod_price.delete(0, "end")
        self.prod_stock.delete(0, "end")
        self._render_stock_list()

    # --- 4. ZÁLOŽKA: STATISTIKY & HISTORIE ---
    def _build_stats_tab(self):
        top_bar = ctk.CTkFrame(self.tab_stats, fg_color="transparent")
        top_bar.pack(fill="x", padx=12, pady=(12, 8))

        self.mode_selector = ctk.CTkSegmentedButton(
            top_bar,
            values=["Prodej zboží", "Doplnění kreditu", "Doplnění zboží"],
            command=self._on_stats_mode_change,
            height=36,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_DEEPEST,
            selected_color=ACCENT_DEEP,
            selected_hover_color=ACCENT_DEEP_HOVER,
            unselected_color=BG_CARD,
            unselected_hover_color=BG_RAISED,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.mode_selector.set("Prodej zboží")
        self.mode_selector.pack(side="left")

        ctk.CTkButton(
            top_bar,
            text="Export do CSV",
            height=36,
            width=136,
            corner_radius=RADIUS_CONTROL,
            fg_color=SUCCESS_BTN,
            hover_color=SUCCESS_BTN_HOVER,
            text_color=TEXT_ON_ACCENT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._export_all_to_csv,
        ).pack(side="right")

        filter_bar = ctk.CTkFrame(
            self.tab_stats,
            corner_radius=RADIUS_CARD,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        filter_bar.pack(fill="x", padx=12, pady=(0, 8))

        # 1. řádek filtrů: Datum a rychlé volby
        row_f1 = ctk.CTkFrame(filter_bar, fg_color="transparent")
        row_f1.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkLabel(row_f1, text="Od", font=ctk.CTkFont(size=13), text_color=TEXT_SECONDARY).pack(side="left", padx=(4, 4))
        self.date_from_entry = DateMaskEntry(row_f1, width=108, height=32, on_enter_callback=self._on_date_from_enter)
        self.date_from_entry.pack(side="left", padx=4)

        ctk.CTkLabel(row_f1, text="Do", font=ctk.CTkFont(size=13), text_color=TEXT_SECONDARY).pack(side="left", padx=(8, 4))
        self.date_to_entry = DateMaskEntry(row_f1, width=108, height=32, on_enter_callback=self._apply_stats_filter)
        self.date_to_entry.pack(side="left", padx=4)

        ctk.CTkButton(
            row_f1,
            text="Filtrovat",
            width=80,
            height=32,
            corner_radius=RADIUS_CONTROL,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=TEXT_ON_ACCENT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._apply_stats_filter,
        ).pack(side="left", padx=8)

        for label, cb in [
            ("Dnes", self._set_filter_today),
            ("7 dní", self._set_filter_week),
            ("1 měsíc", self._set_filter_month),
            ("Vše", self._set_filter_all),
        ]:
            ctk.CTkButton(
                row_f1,
                text=label,
                width=64,
                height=32,
                corner_radius=RADIUS_TAG,
                fg_color=BG_RAISED,
                hover_color=BG_RAISED_HOVER,
                text_color=TEXT_SECONDARY,
                border_width=1,
                border_color=BORDER_SUBTLE,
                command=cb,
            ).pack(side="left", padx=2)

        self.stats_summary_lbl = ctk.CTkLabel(
            row_f1,
            text="",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=ACCENT_TEXT,
        )
        self.stats_summary_lbl.pack(side="right", padx=8)

        # 2. řádek filtrů: Kategorie a Produkt
        self.prod_filter_row = ctk.CTkFrame(filter_bar, fg_color="transparent")
        self.prod_filter_row.pack(fill="x", padx=12, pady=(0, 12))

        ctk.CTkLabel(self.prod_filter_row, text="Kategorie", font=ctk.CTkFont(size=13), text_color=TEXT_SECONDARY).pack(side="left", padx=(4, 6))
        self.stats_cat_filter = ctk.CTkOptionMenu(
            self.prod_filter_row,
            values=["Všechny kategorie"],
            command=self._on_stats_cat_filter_change,
            width=168,
            height=32,
            **_option_menu_style(),
        )
        self.stats_cat_filter.pack(side="left", padx=4)

        ctk.CTkLabel(self.prod_filter_row, text="Produkt", font=ctk.CTkFont(size=13), text_color=TEXT_SECONDARY).pack(side="left", padx=(12, 6))
        self.stats_prod_filter = ctk.CTkOptionMenu(
            self.prod_filter_row,
            values=["Všechny produkty"],
            command=self._on_stats_prod_filter_change,
            width=216,
            height=32,
            **_option_menu_style(),
        )
        self.stats_prod_filter.pack(side="left", padx=4)

        self.stats_top_prod_lbl = ctk.CTkLabel(
            self.prod_filter_row,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
        )
        self.stats_top_prod_lbl.pack(side="right", padx=8)

        self._refresh_stats_filter_options()

        self.table_header_frame = ctk.CTkFrame(
            self.tab_stats,
            height=36,
            corner_radius=RADIUS_CONTROL,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.table_header_frame.pack(fill="x", padx=12, pady=(0, 4))

        self.stats_scroll = ctk.CTkScrollableFrame(
            self.tab_stats,
            corner_radius=RADIUS_CARD,
            fg_color=BG_DEEPEST,
            border_width=1,
            border_color=BORDER_SUBTLE,
            scrollbar_button_color=BG_RAISED,
            scrollbar_button_hover_color=BG_RAISED_HOVER,
        )
        self.stats_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self._set_filter_all()

    def _refresh_stats_filter_options(self):
        cats = ["Všechny kategorie"] + self.categories_list
        current_cat = self.stats_cat_filter.get()
        if current_cat not in cats:
            current_cat = "Všechny kategorie"
        self.stats_cat_filter.configure(values=cats)
        self.stats_cat_filter.set(current_cat)
        self._update_stats_products_options(current_cat)

    def _on_stats_cat_filter_change(self, selected_cat: str):
        self._update_stats_products_options(selected_cat)
        self._apply_stats_filter()

    def _on_stats_prod_filter_change(self, selected_prod: str):
        if selected_prod != "Všechny produkty":
            all_prods = self.products or Database.get_products()
            for p in all_prods.values():
                if p.get("name", "").strip().lower() == selected_prod.strip().lower():
                    cat = p.get("category")
                    if cat:
                        cats = ["Všechny kategorie"] + self.categories_list
                        if cat in cats:
                            self.stats_cat_filter.set(cat)
                            self._update_stats_products_options(cat, preserve_prod=selected_prod)
                    break
        self._apply_stats_filter()

    def _update_stats_products_options(self, selected_cat: str, preserve_prod: str | None = None):
        all_prods = self.products or Database.get_products()
        prod_names = []

        for p in all_prods.values():
            p_cat = p.get("category", "")
            p_name = p.get("name", "")
            if selected_cat == "Všechny kategorie" or p_cat.lower() == selected_cat.lower():
                if p_name and p_name not in prod_names:
                    prod_names.append(p_name)

        prod_names.sort()
        values = ["Všechny produkty"] + prod_names

        current_prod = preserve_prod or self.stats_prod_filter.get()
        if current_prod not in values:
            current_prod = "Všechny produkty"

        self.stats_prod_filter.configure(values=values)
        self.stats_prod_filter.set(current_prod)

    def _set_filter_today(self):
        today_str = date.today().strftime("%d.%m.%Y")
        self.date_from_entry.set_date_str(today_str)
        self.date_to_entry.set_date_str(today_str)
        self._apply_stats_filter()

    def _set_filter_week(self):
        end_d = date.today()
        start_d = end_d - timedelta(days=7)
        self.date_from_entry.set_date_str(start_d.strftime("%d.%m.%Y"))
        self.date_to_entry.set_date_str(end_d.strftime("%d.%m.%Y"))
        self._apply_stats_filter()

    def _set_filter_month(self):
        end_d = date.today()
        start_d = end_d - timedelta(days=30)
        self.date_from_entry.set_date_str(start_d.strftime("%d.%m.%Y"))
        self.date_to_entry.set_date_str(end_d.strftime("%d.%m.%Y"))
        self._apply_stats_filter()

    def _set_filter_all(self):
        self.date_from_entry.set_date_str("")
        self.date_to_entry.set_date_str("")
        self._apply_stats_filter()

    def _on_date_from_enter(self):
        if not self.date_to_entry.get_date_str():
            self.date_to_entry.set_date_str(date.today().strftime("%d.%m.%Y"))
        self._apply_stats_filter()

    def _on_stats_mode_change(self, mode_name: str):
        self.date_from_entry.set_date_str("")
        self.date_to_entry.set_date_str("")

        if mode_name == "Doplnění kreditu":
            self.prod_filter_row.pack_forget()
        else:
            self.prod_filter_row.pack(fill="x", padx=12, pady=(0, 12))
            cats = ["Všechny kategorie"] + self.categories_list
            self.stats_cat_filter.configure(values=cats)
            self.stats_cat_filter.set("Všechny kategorie")
            self._update_stats_products_options("Všechny kategorie", preserve_prod="Všechny produkty")

        self._apply_stats_filter()

    def _parse_filter_dates(self):
        from_str = self.date_from_entry.get_date_str()
        to_str = self.date_to_entry.get_date_str()
        d_from = None
        d_to = None

        if from_str:
            try:
                d_from = datetime.strptime(from_str, "%d.%m.%Y").date()
            except ValueError:
                pass

        if to_str:
            try:
                d_to = datetime.strptime(to_str, "%d.%m.%Y").date()
            except ValueError:
                pass

        return d_from, d_to

    def _apply_stats_filter(self):
        mode = self.mode_selector.get()
        d_from, d_to = self._parse_filter_dates()

        if hasattr(self, "stats_top_prod_lbl"):
            self.stats_top_prod_lbl.configure(text="")

        for w in self.table_header_frame.winfo_children():
            w.destroy()
        for w in self.stats_scroll.winfo_children():
            w.destroy()

        if mode == "Prodej zboží":
            self._render_sales_stats(d_from, d_to)
        elif mode == "Doplnění kreditu":
            self._render_credit_stats(d_from, d_to)
        elif mode == "Doplnění zboží":
            self._render_stock_stats(d_from, d_to)

    @staticmethod
    def _is_date_in_range(dt_val: datetime, d_from, d_to) -> bool:
        if not dt_val:
            return True
        r_date = dt_val.date()
        if d_from and r_date < d_from:
            return False
        if d_to and r_date > d_to:
            return False
        return True

    @staticmethod
    def _parse_timestamp(record: dict) -> datetime:
        ts = record.get("timestamp")
        if ts:
            try:
                return datetime.fromtimestamp(int(ts))
            except Exception:
                pass
        dt_str = record.get("datetime_str")
        if dt_str:
            try:
                return datetime.strptime(dt_str, "%d.%m.%Y %H:%M:%S")
            except Exception:
                pass
        return datetime.now()

    # --- POHLED 1: PRODEJ ZBOŽÍ ---
    def _render_sales_stats(self, d_from, d_to):
        cat_filter = self.stats_cat_filter.get()
        prod_filter = self.stats_prod_filter.get()
        is_filtered = cat_filter != "Všechny kategorie" or prod_filter != "Všechny produkty"

        hdr_font = ctk.CTkFont(size=12, weight="bold")
        if is_filtered:
            headers = [
                ("Číslo obj.", 96, (12, 4)),
                ("Zakoupené zboží", 228, 8),
                ("Celkem", 84, 8),
                ("Vyfiltrováno", 104, 8),
                ("Kdo zakoupil", 144, 8),
                ("Vydal", 100, 8),
                ("Datum a čas", 148, 8),
            ]
        else:
            headers = [
                ("Číslo obj.", 100, (12, 8)),
                ("Zakoupené zboží", 280, 8),
                ("Celková částka", 112, 8),
                ("Kdo zakoupil", 160, 8),
                ("Vydal", 112, 8),
                ("Datum a čas", 160, 8),
            ]

        for title_text, width, padx in headers:
            ctk.CTkLabel(
                self.table_header_frame,
                text=title_text,
                width=width,
                anchor="w",
                font=hdr_font,
                text_color=TEXT_SECONDARY,
            ).pack(side="left", padx=padx, pady=6)

        all_orders = Database.get_all_orders()
        all_prods = self.products or Database.get_products()
        filtered = []
        total_sum = 0.0
        total_filtered_sum = 0.0
        best_sellers: dict[str, int] = {}

        prod_to_cat = {
            p.get("name", "").strip().lower(): p.get("category", "").strip().lower()
            for p in all_prods.values()
            if p.get("name")
        }

        allowed_prods_for_cat = None
        if cat_filter != "Všechny kategorie":
            allowed_prods_for_cat = {
                p.get("name", "").strip().lower()
                for p in all_prods.values()
                if p.get("category", "").strip().lower() == cat_filter.lower()
            }

        for oid, ord_data in all_orders.items():
            dt = self._parse_timestamp(ord_data)
            if not self._is_date_in_range(dt, d_from, d_to):
                continue

            items_detail = ord_data.get("items_detail")
            items_str = ord_data.get("items", "")
            order_filtered_amount = 0.0
            has_matching_item = False

            if items_detail and isinstance(items_detail, list):
                for itm in items_detail:
                    itm_name = itm.get("name", "")
                    itm_cat = itm.get("category", "")
                    itm_cnt = itm.get("count", 1)
                    itm_subtotal = float(itm.get("subtotal", itm.get("price", 0) * itm_cnt))

                    match_cat = True
                    if cat_filter != "Všechny kategorie":
                        if itm_cat.strip().lower() != cat_filter.strip().lower():
                            if not (allowed_prods_for_cat and itm_name.strip().lower() in allowed_prods_for_cat):
                                match_cat = False

                    match_prod = True
                    if prod_filter != "Všechny produkty":
                        if itm_name.strip().lower() != prod_filter.strip().lower():
                            match_prod = False

                    if match_cat and match_prod:
                        has_matching_item = True
                        order_filtered_amount += itm_subtotal

                    if match_cat and itm_name:
                        best_sellers[itm_name] = best_sellers.get(itm_name, 0) + itm_cnt
            else:
                raw_parts = [p.strip() for p in items_str.split(",") if p.strip()]
                for p in raw_parts:
                    m = re.match(r"^(\d+)\s*x\s*(.*)$", p, re.IGNORECASE)
                    if m:
                        p_cnt = int(m.group(1))
                        p_name = m.group(2).strip()
                    else:
                        p_cnt = 1
                        p_name = p.strip()

                    p_name_lower = p_name.lower()
                    p_cat = prod_to_cat.get(p_name_lower, "")

                    match_cat = True
                    if cat_filter != "Všechny kategorie":
                        if p_cat != cat_filter.strip().lower():
                            if not (allowed_prods_for_cat and p_name_lower in allowed_prods_for_cat):
                                match_cat = False

                    match_prod = True
                    if prod_filter != "Všechny produkty":
                        if p_name_lower != prod_filter.strip().lower():
                            match_prod = False

                    if match_cat and match_prod:
                        has_matching_item = True

                    if match_cat and p_name:
                        best_sellers[p_name] = best_sellers.get(p_name, 0) + p_cnt

                if has_matching_item:
                    order_filtered_amount = float(ord_data.get("total", 0))

            if is_filtered and not has_matching_item:
                continue

            filtered.append((dt, oid, ord_data, round(order_filtered_amount, 2)))
            total_sum += float(ord_data.get("total", 0))
            total_filtered_sum += order_filtered_amount

        total_sum = round(total_sum, 2)
        total_filtered_sum = round(total_filtered_sum, 2)

        if prod_filter != "Všechny produkty" or not best_sellers:
            self.stats_top_prod_lbl.configure(text="")
        else:
            sorted_sellers = sorted(best_sellers.items(), key=lambda x: x[1], reverse=True)
            if cat_filter == "Všechny kategorie":
                top3 = sorted_sellers[:3]
                top_items_text = ", ".join(f"{name} ({cnt} ks)" for name, cnt in top3)
                self.stats_top_prod_lbl.configure(text=f"Top 3: {top_items_text}")
            else:
                top1_name, top1_cnt = sorted_sellers[0]
                self.stats_top_prod_lbl.configure(text=f"Nejprodávanější ({cat_filter}): {top1_name} ({top1_cnt} ks)")

        filtered.sort(key=lambda x: x[0], reverse=True)

        if is_filtered:
            self.stats_summary_lbl.configure(
                text=f"Vyfiltrováno: {format_price(total_filtered_sum)} (z {format_price(total_sum)})  |  Objednávek: {len(filtered)}"
            )
        else:
            self.stats_summary_lbl.configure(
                text=f"Celková tržba: {format_price(total_sum)}  |  Objednávek: {len(filtered)}"
            )

        if not filtered:
            ctk.CTkLabel(
                self.stats_scroll,
                text="Žádné záznamy odpovídající filtrům",
                text_color=TEXT_MUTED,
                font=ctk.CTkFont(size=13),
            ).pack(pady=40)
            return

        for dt, oid, order, f_amount in filtered:
            row = ctk.CTkFrame(
                self.stats_scroll,
                fg_color=BG_CARD,
                corner_radius=RADIUS_CONTROL,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            row.pack(fill="x", pady=3, padx=4)

            short_id = f"#{oid[-6:]}" if len(oid) >= 6 else f"#{oid}"
            student_name = order.get("student", "Neznámý")
            chip_uid = order.get("chip_uid", "")
            student_label_str = f"{student_name} ({chip_uid})" if chip_uid else student_name
            completed_by = order.get("completed_by", "—")

            if is_filtered:
                ctk.CTkLabel(row, text=short_id, width=96, anchor="w", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT_MUTED).pack(side="left", padx=(12, 4), pady=8)
                ctk.CTkLabel(row, text=order.get("items", ""), width=228, anchor="w", font=ctk.CTkFont(weight="bold"), text_color=TEXT_PRIMARY).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=format_price(order.get("total", 0)), width=84, anchor="w", text_color=TEXT_SECONDARY).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=format_price(f_amount), width=104, anchor="w", font=ctk.CTkFont(weight="bold"), text_color=ACCENT_TEXT).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=student_label_str, width=144, anchor="w", text_color=TEXT_PRIMARY).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=completed_by, width=100, anchor="w", text_color=TEXT_SECONDARY).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=dt.strftime("%d.%m.%Y %H:%M:%S"), width=148, anchor="w", text_color=TEXT_MUTED).pack(side="left", padx=8)
            else:
                ctk.CTkLabel(row, text=short_id, width=100, anchor="w", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT_MUTED).pack(side="left", padx=(12, 8), pady=8)
                ctk.CTkLabel(row, text=order.get("items", ""), width=280, anchor="w", font=ctk.CTkFont(weight="bold"), text_color=TEXT_PRIMARY).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=format_price(order.get("total", 0)), width=112, anchor="w", font=ctk.CTkFont(weight="bold"), text_color=ACCENT_TEXT).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=student_label_str, width=160, anchor="w", text_color=TEXT_PRIMARY).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=completed_by, width=112, anchor="w", text_color=TEXT_SECONDARY).pack(side="left", padx=8)
                ctk.CTkLabel(row, text=dt.strftime("%d.%m.%Y %H:%M:%S"), width=160, anchor="w", text_color=TEXT_MUTED).pack(side="left", padx=8)

    # --- POHLED 2: DOPLNĚNÍ KREDITU ---
    def _render_credit_stats(self, d_from, d_to):
        hdr_font = ctk.CTkFont(size=12, weight="bold")
        for title_text, width, padx in [
            ("Přidaný kredit", 160, 12),
            ("Zákazník / Čip", 220, 8),
            ("Dobil (účet)", 132, 8),
            ("Datum a čas", 180, 8),
        ]:
            ctk.CTkLabel(
                self.table_header_frame,
                text=title_text,
                width=width,
                anchor="w",
                font=hdr_font,
                text_color=TEXT_SECONDARY,
            ).pack(side="left", padx=padx, pady=6)

        history = Database.get_credit_history()
        filtered = []
        total_credit = 0.0

        for _hid, rec in history.items():
            dt = self._parse_timestamp(rec)
            if self._is_date_in_range(dt, d_from, d_to):
                filtered.append((dt, rec))
                total_credit += float(rec.get("amount", 0))

        total_credit = round(total_credit, 2)
        filtered.sort(key=lambda x: x[0], reverse=True)
        self.stats_summary_lbl.configure(
            text=f"Celkem dobitý kredit: {format_price(total_credit)}  |  Počet dobití: {len(filtered)}"
        )

        if not filtered:
            ctk.CTkLabel(
                self.stats_scroll,
                text="Žádné záznamy o dobití kreditu",
                text_color=TEXT_MUTED,
                font=ctk.CTkFont(size=13),
            ).pack(pady=40)
            return

        for dt, rec in filtered:
            row = ctk.CTkFrame(
                self.stats_scroll,
                fg_color=BG_CARD,
                corner_radius=RADIUS_CONTROL,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            row.pack(fill="x", pady=3, padx=4)

            ctk.CTkLabel(row, text=f"+{format_price(rec.get('amount', 0))}", width=160, anchor="w", font=ctk.CTkFont(size=14, weight="bold"), text_color=SUCCESS).pack(side="left", padx=12, pady=8)
            student_str = f"{rec.get('student', 'Student')} ({rec.get('chip_uid', '')})"
            ctk.CTkLabel(row, text=student_str, width=220, anchor="w", text_color=TEXT_PRIMARY).pack(side="left", padx=8)
            ctk.CTkLabel(row, text=rec.get("created_by", "admin"), width=132, anchor="w", text_color=TEXT_SECONDARY).pack(side="left", padx=8)
            ctk.CTkLabel(row, text=dt.strftime("%d.%m.%Y %H:%M:%S"), width=180, anchor="w", text_color=TEXT_MUTED).pack(side="left", padx=8)

    # --- POHLED 3: DOPLNĚNÍ ZBOŽÍ ---
    def _render_stock_stats(self, d_from, d_to):
        hdr_font = ctk.CTkFont(size=12, weight="bold")
        for title_text, width, padx in [
            ("Počet kusů", 148, 12),
            ("Produkt", 260, 8),
            ("Naskladnil (účet)", 140, 8),
            ("Datum a čas", 180, 8),
        ]:
            ctk.CTkLabel(
                self.table_header_frame,
                text=title_text,
                width=width,
                anchor="w",
                font=hdr_font,
                text_color=TEXT_SECONDARY,
            ).pack(side="left", padx=padx, pady=6)

        history = Database.get_stock_history()
        all_prods = self.products or Database.get_products()
        filtered = []
        total_items = 0

        cat_filter = self.stats_cat_filter.get()
        prod_filter = self.stats_prod_filter.get()

        allowed_prods_for_cat = None
        if cat_filter != "Všechny kategorie":
            allowed_prods_for_cat = {
                p.get("name", "").strip().lower()
                for p in all_prods.values()
                if p.get("category", "").strip().lower() == cat_filter.lower()
            }

        for _hid, rec in history.items():
            dt = self._parse_timestamp(rec)
            if not self._is_date_in_range(dt, d_from, d_to):
                continue

            p_name = rec.get("product_name", "").strip()

            if prod_filter != "Všechny produkty":
                if p_name.lower() != prod_filter.lower():
                    continue

            if allowed_prods_for_cat is not None:
                if p_name.lower() not in allowed_prods_for_cat:
                    continue

            filtered.append((dt, rec))
            total_items += int(rec.get("quantity", 0))

        filtered.sort(key=lambda x: x[0], reverse=True)
        self.stats_summary_lbl.configure(text=f"Celkem naskladněno: {total_items} ks  |  Záznamů: {len(filtered)}")

        if not filtered:
            ctk.CTkLabel(
                self.stats_scroll,
                text="Žádné záznamy o doplnění skladu odpovídající filtrům",
                text_color=TEXT_MUTED,
                font=ctk.CTkFont(size=13),
            ).pack(pady=40)
            return

        for dt, rec in filtered:
            row = ctk.CTkFrame(
                self.stats_scroll,
                fg_color=BG_CARD,
                corner_radius=RADIUS_CONTROL,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            row.pack(fill="x", pady=3, padx=4)

            ctk.CTkLabel(row, text=f"+{rec.get('quantity', 0)} ks", width=148, anchor="w", font=ctk.CTkFont(size=14, weight="bold"), text_color=ACCENT_TEXT).pack(side="left", padx=12, pady=8)
            ctk.CTkLabel(row, text=rec.get("product_name", "Neznámý produkt"), width=260, anchor="w", font=ctk.CTkFont(weight="bold"), text_color=TEXT_PRIMARY).pack(side="left", padx=8)
            ctk.CTkLabel(row, text=rec.get("created_by", "admin"), width=140, anchor="w", text_color=TEXT_SECONDARY).pack(side="left", padx=8)
            ctk.CTkLabel(row, text=dt.strftime("%d.%m.%Y %H:%M:%S"), width=180, anchor="w", text_color=TEXT_MUTED).pack(side="left", padx=8)

    # --- EXPORT VŠECH HISTORICKÝCH DAT DO CSV ---
    def _export_all_to_csv(self):
        default_filename = f"kantyna_kompletni_export_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.csv"
        file_path = filedialog.asksaveasfilename(
            title="Uložit export všech dat do CSV",
            initialfile=default_filename,
            defaultextension=".csv",
            filetypes=[("CSV soubory (*.csv)", "*.csv"), ("Všechny soubory (*.*)", "*.*")],
        )
        if not file_path:
            return

        try:
            all_orders = Database.get_all_orders()
            credit_history = Database.get_credit_history()
            stock_history = Database.get_stock_history()

            orders_list = sorted(
                [(self._parse_timestamp(o), oid, o) for oid, o in all_orders.items()],
                key=lambda x: x[0],
                reverse=True,
            )
            credit_list = sorted(
                [(self._parse_timestamp(c), cid, c) for cid, c in credit_history.items()],
                key=lambda x: x[0],
                reverse=True,
            )
            stock_list = sorted(
                [(self._parse_timestamp(s), sid, s) for sid, s in stock_history.items()],
                key=lambda x: x[0],
                reverse=True,
            )

            with open(file_path, "w", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile, delimiter=";")

                writer.writerow(["KOMPLETNÍ EXPORT DAT - ŠKOLNÍ KANTÝNA"])
                writer.writerow(["Datum a čas exportu", datetime.now().strftime("%d.%m.%Y %H:%M:%S")])
                writer.writerow(["Exportoval", f"{self.current_user.get('name', 'Pokladní')} ({self.current_user.get('role', 'obsluha')})"])
                writer.writerow([])

                writer.writerow(["=== 1. HISTORIE PRODEJE ZBOŽÍ (OBJEDNÁVKY) ==="])
                writer.writerow(["Datum a čas", "Číslo objednávky", "Zákazník", "Čip UID", "Zakoupené položky", "Celková částka (Kč)", "Stav", "Vydal (Účet)"])
                total_sales_sum = 0.0
                for dt, oid, o in orders_list:
                    tot = float(o.get("total", 0))
                    total_sales_sum += tot
                    writer.writerow([
                        dt.strftime("%d.%m.%Y %H:%M:%S"),
                        oid[-8:],
                        o.get("student", "Neznámý"),
                        o.get("chip_uid", ""),
                        o.get("items", ""),
                        format_price(tot),
                        "Vydáno" if o.get("status") == "completed" else "Čekající",
                        o.get("completed_by", "—"),
                    ])
                writer.writerow(["SOUHRN", f"Celkem objednávek: {len(orders_list)}", "", "", "", f"Celková tržba: {format_price(round(total_sales_sum, 2))}", "", ""])
                writer.writerow([])
                writer.writerow([])

                writer.writerow(["=== 2. HISTORIE DOBÍJENÍ KREDITU ==="])
                writer.writerow(["Datum a čas", "Zákazník", "Čip UID", "Dobitá částka (Kč)", "Dobil (Účet)"])
                total_credit_sum = 0.0
                for dt, _cid, c in credit_list:
                    amt = float(c.get("amount", 0))
                    total_credit_sum += amt
                    writer.writerow([
                        dt.strftime("%d.%m.%Y %H:%M:%S"),
                        c.get("student", "Neznámý"),
                        c.get("chip_uid", ""),
                        f"+{format_price(amt)}",
                        c.get("created_by", "admin"),
                    ])
                writer.writerow(["SOUHRN", f"Celkem dobití: {len(credit_list)}", "", f"Celkem dobito: {format_price(round(total_credit_sum, 2))}", ""])
                writer.writerow([])
                writer.writerow([])

                writer.writerow(["=== 3. HISTORIE DOPLŇOVÁNÍ SKLADU ==="])
                writer.writerow(["Datum a čas", "Produkt", "Doplněný počet kusů", "Naskladnil (Účet)"])
                total_stock_count = 0
                for dt, _sid, s in stock_list:
                    qty = int(s.get("quantity", 0))
                    total_stock_count += qty
                    writer.writerow([
                        dt.strftime("%d.%m.%Y %H:%M:%S"),
                        s.get("product_name", "Neznámý"),
                        f"+{qty} ks",
                        s.get("created_by", "admin"),
                    ])
                writer.writerow(["SOUHRN", f"Celkem naskladnění: {len(stock_list)}", f"Celkem kusů: {total_stock_count} ks", ""])

            messagebox.showinfo(
                "Export dokončen",
                f"Všechna data byla vyexportována do souboru:\n{file_path}",
            )
        except Exception as e:
            messagebox.showerror(
                "Chyba při exportu",
                f"Při ukládání souboru došlo k chybě:\n{e}",
            )

    # --- SYNCHRONIZACE S CLOUDEM ---
    def _refresh_all_data(self):
        self.products = Database.get_products()
        self.orders = Database.get_active_orders()
        self._render_stock_list()
        self._render_orders()

    def _start_background_sync(self):
        if self._sync_stop_event:
            self._sync_stop_event.set()
        stop_event = threading.Event()
        self._sync_stop_event = stop_event

        def loop():
            while not stop_event.wait(2):
                try:
                    new_orders = Database.get_active_orders()
                    if not stop_event.is_set() and new_orders != self.orders:
                        self.orders = new_orders
                        self.after(0, self._render_orders)
                except Exception:
                    pass

        threading.Thread(target=loop, daemon=True).start()


if __name__ == "__main__":
    app = CashierApp()
    app.mainloop()
