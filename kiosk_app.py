from __future__ import annotations

import threading
from datetime import datetime

import customtkinter as ctk

from utilities.database import Database
from utilities.image_utils import load_ctk_image
from utilities.rfid_hardware import RFIDHardwareReader
from utilities.ui_theme import (
    ACCENT,
    ACCENT_HOVER,
    ACCENT_TEXT,
    BG_CARD,
    BG_CARD_DISABLED,
    BG_DEEPEST,
    BG_PAGE,
    BG_RAISED,
    BG_RAISED_HOVER,
    BORDER_STRONG,
    BORDER_SUBTLE,
    DANGER_BTN,
    DANGER_BTN_HOVER,
    DANGER_TEXT,
    RADIUS_CARD,
    RADIUS_CONTROL,
    RADIUS_PANEL,
    SUCCESS,
    SUCCESS_BTN,
    SUCCESS_BTN_HOVER,
    TEXT_MUTED,
    TEXT_ON_ACCENT,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    create_status_dot,
    format_price,
)

ctk.set_appearance_mode("dark")


class KioskApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Školní kantýna – Objednávkový kiosek")
        self.geometry("1160x720")
        self.minsize(960, 600)
        self.configure(fg_color=BG_DEEPEST)

        self.products: dict = {}
        self.categories: list[str] = []
        self.cart: dict[str, int] = {}
        self.user_chip: str | None = None
        self.user_data: dict | None = None
        self.selected_category: str = "Vše"
        self._image_cache: dict[str, ctk.CTkImage] = {}
        self._sync_stop_event = threading.Event()

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=1, minsize=312)
        self.grid_rowconfigure(0, weight=1)

        self._build_catalog_panel()
        self._build_sidebar()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Prvotní načtení dat
        self._refresh_products_from_db()

        # Pravidelná aktualizace skladu z Firebase na pozadí (každé 3 sekundy)
        self._start_background_sync()

        # Inicializace a spuštění čtečky RFID čipů (Freenove RC522)
        self.rfid_reader = RFIDHardwareReader(on_chip_scanned_callback=self._on_hardware_chip_scanned)
        self.rfid_reader.start_listening()

    def _on_close(self):
        self._sync_stop_event.set()
        if hasattr(self, "rfid_reader") and self.rfid_reader:
            self.rfid_reader.stop_listening()
        self.destroy()

    def _build_catalog_panel(self):
        self.catalog_frame = ctk.CTkFrame(
            self,
            corner_radius=RADIUS_PANEL,
            fg_color=BG_PAGE,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.catalog_frame.grid(row=0, column=0, padx=16, pady=16, sticky="nsew")

        title_frame = ctk.CTkFrame(self.catalog_frame, fg_color="transparent")
        title_frame.pack(fill="x", padx=20, pady=(20, 12))

        title_label = ctk.CTkLabel(
            title_frame,
            text="Nabídka kantýny",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        )
        title_label.pack(side="left")

        status_wrap = ctk.CTkFrame(title_frame, fg_color="transparent")
        status_wrap.pack(side="right")

        self.sync_dot = create_status_dot(status_wrap, color=SUCCESS, size=8)
        self.sync_dot.pack(side="left", padx=(0, 8))

        self.sync_label = ctk.CTkLabel(
            status_wrap,
            text="Online",
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=12),
        )
        self.sync_label.pack(side="left")

        # Lišta kategorií (přepínací tlačítka)
        self.category_bar = ctk.CTkScrollableFrame(
            self.catalog_frame,
            height=44,
            orientation="horizontal",
            fg_color="transparent",
            scrollbar_button_color=BG_RAISED,
            scrollbar_button_hover_color=BG_RAISED_HOVER,
        )
        self.category_bar.pack(fill="x", padx=16, pady=(0, 8))

        self.scroll_products = ctk.CTkScrollableFrame(
            self.catalog_frame,
            corner_radius=RADIUS_CARD,
            fg_color=BG_DEEPEST,
            border_width=1,
            border_color=BORDER_SUBTLE,
            scrollbar_button_color=BG_RAISED,
            scrollbar_button_hover_color=BG_RAISED_HOVER,
        )
        self.scroll_products.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.scroll_products.grid_columnconfigure((0, 1, 2), weight=1, uniform="catalog_col")

    def _render_category_bar(self):
        for w in self.category_bar.winfo_children():
            w.destroy()

        active_cats = {
            prod.get("category", "").strip()
            for prod in self.products.values()
            if prod.get("category", "").strip()
        }

        ordered_cats = [c for c in self.categories if c in active_cats]
        for c in sorted(active_cats):
            if c not in ordered_cats:
                ordered_cats.append(c)

        categories = ["Vše"] + ordered_cats

        if self.selected_category not in categories:
            self.selected_category = "Vše"

        for cat in categories:
            is_active = cat == self.selected_category
            btn = ctk.CTkButton(
                self.category_bar,
                text=cat,
                width=96,
                height=32,
                corner_radius=RADIUS_CONTROL,
                fg_color=ACCENT if is_active else BG_RAISED,
                hover_color=ACCENT_HOVER if is_active else BG_RAISED_HOVER,
                text_color=TEXT_ON_ACCENT if is_active else TEXT_SECONDARY,
                border_width=0 if is_active else 1,
                border_color=BORDER_SUBTLE,
                font=ctk.CTkFont(size=13, weight="bold" if is_active else "normal"),
                command=lambda c=cat: self._set_category(c),
            )
            btn.pack(side="left", padx=(0, 8), pady=4)

    def _set_category(self, cat: str):
        self.selected_category = cat
        self._render_category_bar()
        self._render_catalog()

    def _render_catalog(self):
        for w in self.scroll_products.winfo_children():
            w.destroy()
        self._image_cache.clear()

        filtered_products = {
            pid: item
            for pid, item in self.products.items()
            if self.selected_category == "Vše" or item.get("category", "").strip() == self.selected_category
        }

        if not filtered_products:
            lbl_empty = ctk.CTkLabel(
                self.scroll_products,
                text=f"V kategorii „{self.selected_category}“ není žádné zboží",
                font=ctk.CTkFont(size=14),
                text_color=TEXT_MUTED,
            )
            lbl_empty.grid(row=0, column=0, columnspan=3, pady=48)
            return

        row = 0
        col = 0
        for pid, item in filtered_products.items():
            stock = item.get("stock", 0)
            is_available = stock > 0
            card = ctk.CTkFrame(
                self.scroll_products,
                corner_radius=RADIUS_CARD,
                fg_color=BG_CARD if is_available else BG_CARD_DISABLED,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")

            # Jednotný čtvercový slot 112x112 pro vyrovnanou výšku všech karet
            img_slot = ctk.CTkFrame(
                card,
                width=112,
                height=112,
                corner_radius=RADIUS_CONTROL,
                fg_color="transparent" if is_available else BG_DEEPEST,
            )
            img_slot.pack(pady=(16, 12))
            img_slot.pack_propagate(False)

            ctk_img = load_ctk_image(item, (112, 112))
            if ctk_img:
                self._image_cache[pid] = ctk_img
                img_lbl = ctk.CTkLabel(img_slot, text="", image=ctk_img)
                img_lbl.pack(expand=True)
            else:
                img_slot.configure(fg_color=BG_RAISED, border_width=1, border_color=BORDER_SUBTLE)
                img_lbl = ctk.CTkLabel(
                    img_slot,
                    text="Bez fotky",
                    font=ctk.CTkFont(size=12),
                    text_color=TEXT_MUTED,
                )
                img_lbl.pack(expand=True)

            name_label = ctk.CTkLabel(
                card,
                text=item.get("name", "Produkt"),
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=TEXT_PRIMARY if is_available else TEXT_MUTED,
                wraplength=180,
            )
            name_label.pack(padx=12, pady=(0, 4))

            price_label = ctk.CTkLabel(
                card,
                text=format_price(item.get("price", 0)),
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=ACCENT_TEXT if is_available else TEXT_MUTED,
            )
            price_label.pack(pady=(0, 4))

            # Stav skladu se stavovou tečkou
            if not is_available:
                stock_text = "Vyprodáno"
                stock_color = DANGER_TEXT
            elif stock <= 5:
                stock_text = f"Poslední kusy: {stock} ks"
                stock_color = DANGER_TEXT
            else:
                stock_text = f"Skladem: {stock} ks"
                stock_color = TEXT_MUTED

            stock_wrap = ctk.CTkFrame(card, fg_color="transparent")
            stock_wrap.pack(pady=(0, 12))

            create_status_dot(stock_wrap, color=stock_color, size=6).pack(side="left", padx=(0, 6))
            ctk.CTkLabel(
                stock_wrap,
                text=stock_text,
                font=ctk.CTkFont(size=12),
                text_color=stock_color,
            ).pack(side="left")

            btn = ctk.CTkButton(
                card,
                text="Přidat" if is_available else "Nedostupné",
                height=36,
                corner_radius=RADIUS_CONTROL,
                state="normal" if is_available else "disabled",
                fg_color=ACCENT if is_available else BG_CARD,
                hover_color=ACCENT_HOVER,
                text_color=TEXT_ON_ACCENT if is_available else TEXT_MUTED,
                text_color_disabled=TEXT_MUTED,
                border_width=0 if is_available else 1,
                border_color=BORDER_SUBTLE,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda p_id=pid: self._add_to_cart(p_id),
            )
            btn.pack(padx=16, pady=(0, 16), fill="x")

            col += 1
            if col > 2:
                col = 0
                row += 1

    def _build_sidebar(self):
        self.side_frame = ctk.CTkFrame(
            self,
            corner_radius=RADIUS_PANEL,
            fg_color=BG_PAGE,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.side_frame.grid(row=0, column=1, padx=(0, 16), pady=16, sticky="nsew")

        # Sekce čip
        self.chip_frame = ctk.CTkFrame(
            self.side_frame,
            fg_color=BG_CARD,
            corner_radius=RADIUS_CARD,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.chip_frame.pack(fill="x", padx=16, pady=(16, 12))

        chip_header = ctk.CTkFrame(self.chip_frame, fg_color="transparent")
        chip_header.pack(fill="x", padx=16, pady=(16, 4))

        self.chip_dot = create_status_dot(chip_header, color=WARNING, size=8)
        self.chip_dot.pack(side="left", padx=(0, 8))

        self.chip_status_label = ctk.CTkLabel(
            chip_header,
            text="Přiložte čip",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=WARNING,
            anchor="w",
        )
        self.chip_status_label.pack(side="left", fill="x", expand=True)

        self.balance_label = ctk.CTkLabel(
            self.chip_frame,
            text="Zůstatek: -- Kč",
            font=ctk.CTkFont(size=14),
            text_color=TEXT_SECONDARY,
            anchor="w",
        )
        self.balance_label.pack(fill="x", padx=16, pady=(0, 16))

        # Košík
        cart_title = ctk.CTkLabel(
            self.side_frame,
            text="Váš košík",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
        )
        cart_title.pack(anchor="w", padx=16, pady=(8, 8))

        self.cart_scroll = ctk.CTkScrollableFrame(
            self.side_frame,
            height=240,
            corner_radius=RADIUS_CARD,
            fg_color=BG_DEEPEST,
            border_width=1,
            border_color=BORDER_SUBTLE,
            scrollbar_button_color=BG_RAISED,
            scrollbar_button_hover_color=BG_RAISED_HOVER,
        )
        self.cart_scroll.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self.empty_cart_label = ctk.CTkLabel(
            self.cart_scroll,
            text="Košík je prázdný",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_MUTED,
        )
        self.empty_cart_label.pack(pady=32)

        total_row = ctk.CTkFrame(self.side_frame, fg_color="transparent")
        total_row.pack(fill="x", padx=16, pady=(4, 12))

        ctk.CTkLabel(
            total_row,
            text="Celkem",
            font=ctk.CTkFont(size=14),
            text_color=TEXT_SECONDARY,
        ).pack(side="left")

        self.total_label = ctk.CTkLabel(
            total_row,
            text="0 Kč",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=ACCENT_TEXT,
        )
        self.total_label.pack(side="right")

        self.order_btn = ctk.CTkButton(
            self.side_frame,
            text="Objednat a zaplatit",
            height=44,
            corner_radius=RADIUS_CONTROL,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color=SUCCESS_BTN,
            hover_color=SUCCESS_BTN_HOVER,
            text_color=TEXT_ON_ACCENT,
            command=self._submit_order,
        )
        self.order_btn.pack(fill="x", padx=16, pady=(0, 8))

        self.clear_btn = ctk.CTkButton(
            self.side_frame,
            text="Vysypat košík",
            height=36,
            corner_radius=RADIUS_CONTROL,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=DANGER_BTN,
            hover_color=DANGER_BTN_HOVER,
            text_color=TEXT_ON_ACCENT,
            command=self._clear_cart,
        )
        self.clear_btn.pack(fill="x", padx=16, pady=(0, 16))

    def _set_chip_ui(self, text: str, color: str):
        self.chip_dot.configure(fg_color=color)
        self.chip_status_label.configure(text=text, text_color=color)

    def _refresh_products_from_db(self):
        self.categories = Database.get_categories()
        new_prods = Database.get_products()
        if new_prods:
            self.products = new_prods
        self._render_category_bar()
        self._render_catalog()

    def _start_background_sync(self):
        stop_event = self._sync_stop_event

        def loop():
            while not stop_event.wait(3):
                try:
                    new_prods = Database.get_products()
                    new_cats = Database.get_categories()
                    changed = False

                    if new_cats != self.categories:
                        self.categories = new_cats
                        changed = True

                    if new_prods and new_prods != self.products:
                        self.products = new_prods
                        changed = True

                    if changed and not stop_event.is_set():
                        self.after(0, self._render_category_bar)
                        self.after(0, self._render_catalog)

                    if self.user_chip and not stop_event.is_set():
                        user = Database.get_user_by_chip(self.user_chip)
                        curr_balance = self.user_data.get("balance") if self.user_data else None
                        if user and user.get("balance") != curr_balance:
                            self.user_data = user
                            self.after(
                                0,
                                lambda u=user: self.balance_label.configure(
                                    text=f"Zůstatek: {format_price(u.get('balance', 0))}",
                                    text_color=TEXT_PRIMARY,
                                ),
                            )
                except Exception:
                    pass

        threading.Thread(target=loop, daemon=True).start()

    def _on_hardware_chip_scanned(self, chip_uid: str):
        """Voláno na pozadí při fyzickém přiložení čipu k RFID čtečce."""
        if not self._sync_stop_event.is_set():
            self.after(0, lambda uid=chip_uid: self._process_scanned_chip(uid))

    def _process_scanned_chip(self, chip_id: str):
        RFIDHardwareReader.beep_async()
        user = Database.get_user_by_chip(chip_id)
        if user:
            self.user_chip = chip_id
            self.user_data = user
            name = user.get("name", "Student")
            balance = user.get("balance", 0)
            self._set_chip_ui(f"Přihlášen: {name}", SUCCESS)
            self.balance_label.configure(text=f"Zůstatek: {format_price(balance)}", text_color=TEXT_PRIMARY)
        else:
            self._set_chip_ui(f"Neznámý čip ({chip_id[:8]})", DANGER_TEXT)

    def _add_to_cart(self, pid: str):
        product = self.products.get(pid)
        if not product:
            return
        curr_in_cart = self.cart.get(pid, 0)
        if curr_in_cart < product.get("stock", 0):
            self.cart[pid] = curr_in_cart + 1
            self._update_cart_ui()

    def _clear_cart(self):
        self.cart.clear()
        self._update_cart_ui()

    def _update_cart_ui(self):
        for w in self.cart_scroll.winfo_children():
            w.destroy()

        if not self.cart:
            self.empty_cart_label = ctk.CTkLabel(
                self.cart_scroll,
                text="Košík je prázdný",
                font=ctk.CTkFont(size=13),
                text_color=TEXT_MUTED,
            )
            self.empty_cart_label.pack(pady=32)
            self.total_label.configure(text="0 Kč")
            return

        total = 0.0
        for pid, count in self.cart.items():
            product = self.products.get(pid, {})
            price = round(float(product.get("price", 0)), 2)
            subtotal = round(price * count, 2)
            total += subtotal

            row = ctk.CTkFrame(
                self.cart_scroll,
                fg_color=BG_CARD,
                corner_radius=RADIUS_CONTROL,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            row.pack(fill="x", pady=4, padx=4)

            left_col = ctk.CTkFrame(row, fg_color="transparent")
            left_col.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=8)

            ctk.CTkLabel(
                left_col,
                text=product.get("name", "Položka"),
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).pack(fill="x")

            ctk.CTkLabel(
                left_col,
                text=f"{count}× {format_price(price)}",
                font=ctk.CTkFont(size=12),
                text_color=TEXT_MUTED,
                anchor="w",
            ).pack(fill="x")

            ctk.CTkLabel(
                row,
                text=format_price(subtotal),
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=ACCENT_TEXT,
                anchor="e",
            ).pack(side="right", padx=(0, 12), pady=8)

        total = round(total, 2)
        self.total_label.configure(text=format_price(total))

    def _submit_order(self):
        if not self.cart:
            return
        if not self.user_chip or not self.user_data:
            self._set_chip_ui("Nejdříve přiložte čip", DANGER_TEXT)
            return

        total = round(
            sum(
                float(self.products[pid].get("price", 0)) * count
                for pid, count in self.cart.items()
                if pid in self.products
            ),
            2,
        )
        user_balance = round(float(self.user_data.get("balance", 0)), 2)

        if user_balance < total:
            self.balance_label.configure(
                text=f"Nedostatek kreditu ({format_price(user_balance)})",
                text_color=DANGER_TEXT,
            )
            return

        new_balance = round(user_balance - total, 2)
        Database.update_user_balance(self.user_chip, new_balance)
        self.user_data["balance"] = new_balance

        order_items_text = []
        items_detail = []
        for pid, count in self.cart.items():
            prod = self.products.get(pid)
            if not prod:
                continue
            p_name = prod.get("name", "Produkt")
            p_price = round(float(prod.get("price", 0)), 2)
            p_cat = prod.get("category", "Slané")
            p_subtotal = round(p_price * count, 2)

            new_stock = max(0, prod.get("stock", 0) - count)
            Database.update_stock(pid, new_stock)
            self.products[pid]["stock"] = new_stock

            order_items_text.append(f"{count}x {p_name}")
            items_detail.append({
                "product_id": pid,
                "name": p_name,
                "count": count,
                "price": p_price,
                "category": p_cat,
                "subtotal": p_subtotal,
            })

        now = datetime.now()
        order_data = {
            "chip_uid": self.user_chip,
            "student": self.user_data.get("name", "Student"),
            "items": ", ".join(order_items_text),
            "items_detail": items_detail,
            "total": total,
            "status": "pending",
            "timestamp": int(now.timestamp()),
            "datetime_str": now.strftime("%d.%m.%Y %H:%M:%S"),
        }
        Database.create_order(order_data)

        self.balance_label.configure(text=f"Zůstatek: {format_price(new_balance)}", text_color=TEXT_PRIMARY)
        self._set_chip_ui("Objednávka odeslána", SUCCESS)
        self.cart.clear()
        self._update_cart_ui()
        self._render_category_bar()
        self._render_catalog()


if __name__ == "__main__":
    app = KioskApp()
    app.mainloop()
