#!/usr/bin/env python3
"""Desktop lighting controls for the Mancer Lead C1."""

import contextlib
import io
import tkinter as tk
from tkinter import colorchooser

import mancer_ctl


BG = "#0b0c0a"
PANEL = "#111310"
PANEL_ALT = "#171916"
LINE = "#30332f"
TEXT = "#f1f2ef"
MUTED = "#969b93"
ACCENT = "#ff3b30"
DISABLED = "#5d625a"
FONT = "TkFixedFont"

EFFECTS = {
    "off": ("Apagado", "Desliga a iluminação"),
    "standard": ("Fixo", "Mantém a iluminação acesa"),
    "breathing-dpi": ("Pulsação DPI", "Acende e apaga em ciclos"),
    "cycle-breathing": ("Ciclo de cores", "Alterna as cores em ciclos"),
    "neon": ("Neon", "Efeito Neon"),
    "wave": ("Wave", "Efeito Wave"),
}

BUTTON_ACTION_LABELS = {
    "off": "Desativado",
    "left-click": "Clique esquerdo",
    "right-click": "Clique direito",
    "middle-click": "Clique do meio",
    "backward": "Voltar",
    "forward": "Avançar",
    "scroll-up": "Rolar para cima",
    "scroll-down": "Rolar para baixo",
    "dpi-cycle": "Alternar DPI",
    "dpi-up": "Aumentar DPI",
    "dpi-down": "Diminuir DPI",
    "light-mode-switch": "Trocar modo de luz",
}
BUTTON_POSITIONS = {
    2: "Botão direito",
    3: "Clique da rodinha",
    4: "Lateral · voltar",
    5: "Lateral · avançar",
    6: "DPI",
    7: "Iluminação",
}


class MancerLightingApp:
    def __init__(self, root):
        self.root = root
        self.effect = tk.StringVar(value=mancer_ctl.last_effect())
        self.intensity = tk.IntVar(value=255)
        self.speed = tk.StringVar(value="medium")
        self.dpi_color_values = list(mancer_ctl.dpi_stage_colors())
        self.effect_buttons = {}
        self.speed_buttons = {}
        self.dpi_window = None
        self.mapper_window = None

        root.title("Mancer Lead C1 — Controle Linux")
        root.geometry("1024x760")
        root.minsize(860, 700)
        root.configure(bg=BG)

        self._build()
        self._update_controls()
        self._refresh_device()

    def _label(self, parent, text, *, size=10, color=TEXT, weight="normal", **kw):
        return tk.Label(
            parent,
            text=text,
            bg=parent.cget("bg"),
            fg=color,
            font=(FONT, size, weight),
            **kw,
        )

    def _button(self, parent, text, command, *, bg=PANEL, fg=TEXT, active_bg=PANEL_ALT,
                active_fg=TEXT, padx=12, pady=9, anchor="center", state="normal"):
        return tk.Button(
            parent,
            text=text,
            command=command,
            anchor=anchor,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=active_fg,
            disabledforeground=DISABLED,
            relief="flat",
            bd=0,
            borderwidth=0,
            highlightthickness=0,
            overrelief="flat",
            padx=padx,
            pady=pady,
            cursor="hand2" if state == "normal" else "arrow",
            font=(FONT, 10),
            state=state,
        )

    def _panel(self, parent, **grid):
        frame = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        frame.grid(**grid)
        return frame

    def _build(self):
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        header = tk.Frame(self.root, bg=BG, padx=28, pady=22)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        self._label(header, "MANCER", size=18, weight="bold").grid(row=0, column=0, sticky="w")
        self._label(header, "Lead C1 · Controle Linux", size=10, color=MUTED).grid(
            row=1, column=0, sticky="w", pady=(4, 0)
        )

        nav = tk.Frame(header, bg=BG)
        nav.grid(row=0, column=1, rowspan=2, sticky="e")
        self.lighting_tab = self._button(
            nav, "Iluminação", lambda: self._show_tab("lighting"),
            bg=ACCENT, fg=BG, active_bg="#ff665d", active_fg=BG, padx=16,
        )
        self.lighting_tab.grid(row=0, column=0, padx=(0, 8))
        self.dpi_tab = self._button(
            nav, "DPI", self._open_dpi_window,
            bg=PANEL, fg=TEXT, active_bg=PANEL_ALT, padx=16,
        )
        self.dpi_tab.grid(row=0, column=1)
        self.button_tab = self._button(
            nav, "Botões", self._open_button_mapper,
            bg=PANEL, fg=TEXT, active_bg=PANEL_ALT, padx=16,
        )
        self.button_tab.grid(row=0, column=2, padx=(8, 0))

        self.body = tk.Frame(self.root, bg=BG, padx=28)
        self.body.grid(row=1, column=0, sticky="nsew")
        self.body.grid_columnconfigure(0, minsize=246)
        self.body.grid_columnconfigure(1, weight=1)
        self.body.grid_rowconfigure(0, weight=1)
        self._build_effects(self.body)
        self._build_controls(self.body)

        footer = tk.Frame(self.root, bg=BG, padx=28, pady=18)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        tk.Frame(footer, bg=LINE, height=1).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self.status_label = self._label(footer, "Selecione um efeito e aplique no mouse.", size=9, color=MUTED)
        self.status_label.grid(row=1, column=0, sticky="w")
        self.device_label = self._label(footer, "Verificando dispositivo…", size=9, color=MUTED)
        self.device_label.grid(row=1, column=1, padx=(0, 20), sticky="e")
        self.apply_button = self._button(
            footer, "APLICAR", self._apply, bg=ACCENT, fg=BG,
            active_bg="#ff665d", active_fg=BG, padx=23, pady=10,
        )
        self.apply_button.configure(font=(FONT, 10, "bold"))
        self.apply_button.grid(row=1, column=2, sticky="e")

    def _build_effects(self, parent):
        panel = self._panel(parent, row=0, column=0, sticky="nsew", padx=(0, 16))
        panel.grid_columnconfigure(0, weight=1)
        self._label(panel, "EFEITOS", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w", padx=18, pady=(20, 13)
        )

        for row, (key, (name, description)) in enumerate(EFFECTS.items(), start=1):
            button = self._button(
                panel,
                f"{name}\n{description}",
                lambda effect=key: self._select_effect(effect),
                anchor="w",
                padx=13,
                pady=10,
            )
            button.configure(justify="left", font=(FONT, 9))
            button.grid(row=row, column=0, sticky="ew", padx=8, pady=3)
            self.effect_buttons[key] = button

        tk.Frame(panel, bg=LINE, height=1).grid(row=7, column=0, sticky="ew", padx=16, pady=(17, 14))
        self._label(
            panel,
            "Os seis efeitos foram confirmados no Lead C1.",
            size=9,
            color=MUTED,
            wraplength=195,
            justify="left",
        ).grid(row=8, column=0, sticky="w", padx=18, pady=(0, 18))

    def _build_controls(self, parent):
        panel = self._panel(parent, row=0, column=1, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(2, weight=1)

        title_row = tk.Frame(panel, bg=PANEL, padx=22, pady=18)
        title_row.grid(row=0, column=0, sticky="ew")
        title_row.grid_columnconfigure(0, weight=1)
        self._label(title_row, "ILUMINAÇÃO", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w"
        )
        self.effect_title = self._label(title_row, "Fixo", size=16, weight="bold")
        self.effect_title.grid(row=1, column=0, sticky="w", pady=(7, 0))

        preview = tk.Frame(panel, bg=PANEL, padx=22)
        preview.grid(row=1, column=0, sticky="ew")
        preview.grid_columnconfigure(0, weight=1)
        self.preview = tk.Canvas(preview, height=164, bg=BG, highlightthickness=1, highlightbackground=LINE)
        self.preview.grid(row=0, column=0, sticky="ew")
        self.preview.bind("<Configure>", lambda _event: self._draw_mouse())
        self.preview_caption = self._label(
            preview,
            "Prévia gráfica do efeito · o app não lê o estado atual do LED",
            size=8,
            color=MUTED,
        )
        self.preview_caption.grid(row=1, column=0, sticky="w", pady=(8, 0))

        controls = tk.Frame(panel, bg=PANEL, padx=22, pady=18)
        controls.grid(row=2, column=0, sticky="new")
        controls.grid_columnconfigure(0, weight=1)

        self.intensity_section = tk.Frame(controls, bg=PANEL)
        self.intensity_section.grid(row=0, column=0, sticky="ew", pady=(0, 17))
        self.intensity_section.grid_columnconfigure(0, weight=1)
        self._label(self.intensity_section, "BRILHO", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w"
        )
        self.intensity_value = self._label(self.intensity_section, "255 / 255", size=9, color=ACCENT, weight="bold")
        self.intensity_value.grid(row=0, column=1, sticky="e")
        self.intensity_scale = tk.Scale(
            self.intensity_section,
            from_=0,
            to=255,
            orient="horizontal",
            variable=self.intensity,
            command=self._on_intensity,
            showvalue=False,
            resolution=1,
            sliderlength=16,
            width=5,
            bd=0,
            highlightthickness=0,
            troughcolor=LINE,
            bg=PANEL,
            fg=TEXT,
            activebackground=ACCENT,
            sliderrelief="flat",
            relief="flat",
            state="normal",
        )
        self.intensity_scale.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))

        speed = tk.Frame(controls, bg=PANEL)
        speed.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        speed.grid_columnconfigure(0, weight=1)
        self._label(speed, "VELOCIDADE", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w"
        )
        speed_row = tk.Frame(speed, bg=PANEL)
        speed_row.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        for index, value in enumerate(("slow", "medium", "fast")):
            label = {"slow": "Lenta", "medium": "Média", "fast": "Rápida"}[value]
            button = self._button(
                speed_row, label, lambda selected=value: self._select_speed(selected),
                bg=BG, fg=MUTED, active_bg=PANEL_ALT, active_fg=TEXT, padx=10, pady=8,
            )
            button.configure(font=(FONT, 9))
            button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 6, 0))
            speed_row.grid_columnconfigure(index, weight=1)
            self.speed_buttons[value] = button

        color_card = tk.Frame(controls, bg=PANEL_ALT, highlightbackground=LINE, highlightthickness=1)
        color_card.grid(row=2, column=0, sticky="ew")
        color_card.grid_columnconfigure(0, weight=1)
        self._label(color_card, "COR POR ESTÁGIO", size=9, color=TEXT, weight="bold").grid(
            row=0, column=0, sticky="w", padx=12, pady=(11, 5)
        )
        self._label(
            color_card,
            "A troca de cor por estágio foi confirmada no Wave. Ao aplicar uma cor, o app ativa esse modo. A paleta geral continua sem comando RGB confirmado.",
            size=8,
            color=MUTED,
            wraplength=520,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=12, pady=(0, 11))

    def _select_effect(self, effect):
        self.effect.set(effect)
        self._update_controls()

    def _select_speed(self, speed):
        self.speed.set(speed)
        self._update_controls()

    def _on_intensity(self, value):
        self.intensity_value.configure(text=f"{int(float(value))} / 255")
        self._draw_mouse()

    def _update_controls(self):
        effect = self.effect.get()
        name, _description = EFFECTS[effect]
        self.effect_title.configure(text=name)

        for key, button in self.effect_buttons.items():
            selected = key == effect
            button.configure(
                fg=TEXT if selected else MUTED,
                bg=PANEL_ALT if selected else PANEL,
                font=(FONT, 9, "bold" if selected else "normal"),
                highlightbackground=ACCENT if selected else PANEL,
                highlightthickness=2 if selected else 0,
            )

        has_intensity = effect in mancer_ctl.INTENSITY_EFFECTS
        has_speed = effect in mancer_ctl.SPEED_FIELDS
        self.intensity_scale.configure(state="normal" if has_intensity else "disabled")
        self.intensity_value.configure(
            text=f"{self.intensity.get()} / 255",
            fg=ACCENT if has_intensity else DISABLED,
        )
        for key, button in self.speed_buttons.items():
            selected = self.speed.get() == key and has_speed
            button.configure(
                state="normal" if has_speed else "disabled",
                fg=ACCENT if selected else MUTED if has_speed else DISABLED,
                bg=PANEL_ALT if selected else BG,
            )
        self._draw_mouse()

    def _draw_mouse(self):
        canvas = self.preview
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 300)
        height = max(canvas.winfo_height(), 130)
        cx, cy = width // 2, height // 2 + 2
        scale = min(width / 430, height / 160)
        half_w, half_h = 42 * scale, 65 * scale
        outline = "#555a53"
        fill = "#20231f"
        if self.effect.get() == "wave" and self.intensity.get() > 0:
            lit = self._format_rgb(self.dpi_color_values[0])
        else:
            lit = ACCENT if self.effect.get() != "off" and self.intensity.get() > 0 else "#3c403a"
        canvas.create_oval(cx - half_w, cy - half_h, cx + half_w, cy + half_h, fill=fill, outline=outline, width=2)
        canvas.create_rectangle(cx - 1, cy - half_h + 5, cx + 1, cy - 13 * scale, fill=outline, outline="")
        canvas.create_oval(cx - 6 * scale, cy - half_h + 13, cx + 6 * scale, cy - 25 * scale, fill="#393d37", outline=outline)
        canvas.create_line(cx - 24 * scale, cy - 20 * scale, cx - 24 * scale, cy + 32 * scale, fill=lit, width=3)
        canvas.create_line(cx + 24 * scale, cy - 20 * scale, cx + 24 * scale, cy + 32 * scale, fill=lit, width=3)
        canvas.create_line(cx, cy - half_h + 7, cx, cy - 17 * scale, fill=outline, width=1)
        canvas.create_text(16, 14, anchor="nw", text="LEAD C1", fill=MUTED, font=(FONT, 8, "bold"))
        canvas.create_text(width - 16, 14, anchor="ne", text="PRÉVIA", fill=MUTED, font=(FONT, 8, "bold"))

    def _show_tab(self, _name):
        self.status_label.configure(text="Selecione um efeito e aplique no mouse.", fg=MUTED)

    def _open_dpi_window(self):
        if self.dpi_window and self.dpi_window.winfo_exists():
            self.dpi_window.deiconify()
            self.dpi_window.lift()
            self.dpi_window.focus_force()
            return

        window = tk.Toplevel(self.root)
        self.dpi_window = window
        window.title("Mancer Lead C1 — Etapas de DPI")
        window.geometry("760x670")
        window.minsize(700, 620)
        window.configure(bg=BG)
        window.transient(self.root)
        window.grid_columnconfigure(0, weight=1)
        window.grid_rowconfigure(1, weight=1)
        window.protocol("WM_DELETE_WINDOW", self._close_dpi_window)

        header = tk.Frame(window, bg=BG, padx=26, pady=20)
        header.grid(row=0, column=0, sticky="ew")
        self._label(header, "Etapas de DPI", size=15, weight="bold").pack(anchor="w")
        self._label(
            header,
            "Ajuste oito níveis de 200 a 12 400 DPI, em passos de 100, e escolha a cor por estágio. A etapa 1 mudou de cor no modo Wave; ao aplicar uma cor, o app seleciona Wave. Valores capturados acima do limite são mantidos se o estágio não for alterado. O mouse não devolve leitura do perfil.",
            size=9,
            color=MUTED,
            wraplength=700,
            justify="left",
        ).pack(anchor="w", pady=(6, 0))

        panel = self._panel(window, row=1, column=0, sticky="nsew", padx=26, pady=(0, 16))
        panel.grid_columnconfigure(0, weight=1)
        self.dpi_touched = set()
        self.dpi_color_touched = set()
        self.dpi_vars = []
        self.dpi_labels = []
        self.dpi_color_values = list(mancer_ctl.dpi_stage_colors())
        self.dpi_color_buttons = []
        for stage, raw_value in enumerate(mancer_ctl.dpi_stage_values()):
            value = min(mancer_ctl.DPI_MAX, max(mancer_ctl.DPI_MIN, raw_value))
            variable = tk.StringVar(value=str(value))
            self.dpi_vars.append(variable)
            row = tk.Frame(panel, bg=PANEL, padx=18, pady=5)
            row.grid(row=stage, column=0, sticky="ew")
            row.grid_columnconfigure(1, weight=1)
            self._label(row, f"ETAPA {stage + 1}", size=9, color=MUTED, weight="bold").grid(
                row=0, column=0, sticky="w", padx=(0, 16)
            )
            scale = tk.Scale(
                row,
                from_=mancer_ctl.DPI_MIN,
                to=mancer_ctl.DPI_MAX,
                orient="horizontal",
                variable=variable,
                showvalue=False,
                resolution=100,
                sliderlength=16,
                width=5,
                bd=0,
                highlightthickness=0,
                troughcolor=LINE,
                bg=PANEL,
                fg=TEXT,
                activebackground=ACCENT,
                sliderrelief="flat",
                relief="flat",
            )
            scale.grid(row=0, column=1, sticky="ew")
            label = self._label(row, f"{value:,} DPI".replace(",", " "), size=9, color=TEXT, weight="bold")
            label.grid(row=0, column=2, sticky="e", padx=(14, 0))
            self.dpi_labels.append(label)
            value_entry = tk.Spinbox(
                row,
                from_=mancer_ctl.DPI_MIN,
                to=mancer_ctl.DPI_MAX,
                increment=100,
                textvariable=variable,
                command=lambda index=stage: self._on_dpi_change(
                    index, self.dpi_vars[index].get()
                ),
                width=7,
                justify="right",
                bg=BG,
                fg=TEXT,
                buttonbackground=PANEL_ALT,
                insertbackground=TEXT,
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=LINE,
                highlightcolor=ACCENT,
                font=(FONT, 9),
            )
            value_entry.grid(row=0, column=3, sticky="e", padx=(14, 0))
            color = self._format_rgb(self.dpi_color_values[stage])
            color_button = tk.Button(
                row,
                text="Cor",
                command=lambda index=stage: self._choose_dpi_color(index, window),
                bg=color,
                fg=BG if sum(self.dpi_color_values[stage]) > 380 else TEXT,
                activebackground=color,
                activeforeground=TEXT,
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=LINE,
                padx=8,
                pady=4,
                cursor="hand2",
                font=(FONT, 8),
            )
            color_button.grid(row=0, column=4, sticky="e", padx=(12, 0))
            self.dpi_color_buttons.append(color_button)
            variable.trace_add(
                "write",
                lambda *_args, index=stage: self._on_dpi_change(
                    index, self.dpi_vars[index].get()
                ),
            )

        footer = tk.Frame(window, bg=BG, padx=26, pady=16)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        self.dpi_status = self._label(footer, "Altere o DPI ou a cor de uma etapa.", size=9, color=MUTED)
        self.dpi_status.grid(row=0, column=0, sticky="w")
        self._button(
            footer, "APLICAR", lambda: self._apply_dpi(window),
            bg=ACCENT, fg=BG, active_bg="#ff665d", active_fg=BG, padx=20, pady=10,
        ).grid(row=0, column=1, sticky="e")

    @staticmethod
    def _format_rgb(color):
        return "#%02X%02X%02X" % tuple(color)

    def _choose_dpi_color(self, stage, window):
        selected, color_hex = colorchooser.askcolor(
            color=self._format_rgb(self.dpi_color_values[stage]),
            parent=window,
            title=f"Cor da etapa {stage + 1}",
        )
        if not color_hex or not selected:
            return
        self.dpi_color_values[stage] = tuple(round(channel) for channel in selected)
        color = self._format_rgb(self.dpi_color_values[stage])
        self.dpi_color_buttons[stage].configure(
            bg=color,
            fg=BG if sum(self.dpi_color_values[stage]) > 380 else TEXT,
            activebackground=color,
        )
        self.dpi_color_touched.add(stage)
        self._draw_mouse()
        self.dpi_status.configure(
            text=f"Cor da etapa {stage + 1} pronta para aplicar.",
            fg=ACCENT,
        )

    def _on_dpi_change(self, stage, value):
        try:
            dpi = int(float(value))
        except (TypeError, ValueError):
            self.dpi_status.configure(text="Digite um valor de DPI válido.", fg="#ff665c")
            return
        if not mancer_ctl.DPI_MIN <= dpi <= mancer_ctl.DPI_MAX or dpi % 100:
            self.dpi_status.configure(
                text="Use de 200 a 12 400 DPI, em passos de 100.", fg="#ff665c"
            )
            return
        self.dpi_touched.add(stage)
        self.dpi_labels[stage].configure(text=f"{dpi:,} DPI".replace(",", " "))
        self.dpi_status.configure(
            text=f"Etapa {stage + 1} pronta para aplicar.",
            fg=ACCENT,
        )

    def _close_dpi_window(self):
        if self.dpi_window and self.dpi_window.winfo_exists():
            self.dpi_window.destroy()
        self.dpi_window = None

    def _open_button_mapper(self):
        if self.mapper_window and self.mapper_window.winfo_exists():
            self.mapper_window.deiconify()
            self.mapper_window.lift()
            self.mapper_window.focus_force()
            return

        window = tk.Toplevel(self.root)
        self.mapper_window = window
        window.title("Mancer Lead C1 — Mapeamento de botões")
        window.geometry("760x600")
        window.minsize(700, 540)
        window.configure(bg=BG)
        window.transient(self.root)
        window.grid_columnconfigure(0, weight=1)
        window.protocol("WM_DELETE_WINDOW", self._close_button_mapper)

        header = tk.Frame(window, bg=BG, padx=26, pady=20)
        header.grid(row=0, column=0, sticky="ew")
        self._label(header, "Mapeamento de botões", size=15, weight="bold").pack(anchor="w")
        self._label(
            header,
            (
                "Escolha a função dos botões 2 a 7. O botão 1 fica como clique esquerdo. "
                "A lista traz os códigos confirmados no protocolo HID; ao aplicar, o efeito "
                "selecionado no painel principal também é reenviado."
            ),
            size=9,
            color=MUTED,
            wraplength=700,
            justify="left",
        ).pack(anchor="w", pady=(6, 0))

        panel = self._panel(window, row=1, column=0, sticky="nsew", padx=26, pady=(0, 14))
        panel.grid_columnconfigure(2, weight=1)

        fixed = tk.Frame(panel, bg=PANEL_ALT, padx=16, pady=11)
        fixed.grid(row=0, column=0, columnspan=3, sticky="ew", padx=12, pady=(12, 6))
        self._label(fixed, "BOTÃO 1", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w", padx=(0, 18)
        )
        self._label(fixed, "Clique esquerdo", size=10).grid(row=0, column=1, sticky="w")
        self._label(fixed, "FIXO", size=8, color=ACCENT, weight="bold").grid(
            row=0, column=2, sticky="e", padx=(20, 0)
        )
        fixed.grid_columnconfigure(2, weight=1)

        self.button_values = list(mancer_ctl.button_mappings())
        self.button_touched = set()
        self.button_vars = {}
        for stage, button_number in enumerate(range(2, 8)):
            row = tk.Frame(panel, bg=PANEL, padx=16, pady=6)
            row.grid(row=stage + 1, column=0, columnspan=3, sticky="ew", padx=12)
            row.grid_columnconfigure(2, weight=1)
            self._label(row, f"BOTÃO {button_number}", size=9, color=MUTED, weight="bold").grid(
                row=0, column=0, sticky="w", padx=(0, 18)
            )
            self._label(row, BUTTON_POSITIONS[button_number], size=9).grid(
                row=0, column=1, sticky="w", padx=(0, 14)
            )
            variable = tk.StringVar(value=f"{BUTTON_ACTION_LABELS[self.button_values[stage]]}  ▾")
            self.button_vars[stage] = variable
            menu = tk.Menu(
                row,
                tearoff=0,
                bg=PANEL_ALT,
                fg=TEXT,
                activebackground=ACCENT,
                activeforeground=BG,
                font=(FONT, 9),
            )
            for action, label in BUTTON_ACTION_LABELS.items():
                menu.add_command(
                    label=label,
                    command=lambda index=stage, selected=action: self._select_button_action(
                        index, selected
                    ),
                )
            selector = tk.Button(
                row,
                textvariable=variable,
                bg=BG,
                fg=TEXT,
                activebackground=PANEL_ALT,
                activeforeground=TEXT,
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=LINE,
                padx=12,
                pady=8,
                anchor="w",
                font=(FONT, 9),
                cursor="hand2",
            )
            selector.configure(
                command=lambda popup=menu, trigger=selector: self._show_button_menu(
                    popup, trigger
                )
            )
            selector.grid(row=0, column=2, sticky="ew")

        footer = tk.Frame(window, bg=BG, padx=26, pady=16)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        self.button_status = self._label(
            footer, "Altere uma função e aplique no mouse.", size=9, color=MUTED
        )
        self.button_status.grid(row=0, column=0, sticky="w")
        self._button(
            footer, "PADRÃO", self._restore_button_defaults,
            bg=PANEL, fg=TEXT, active_bg=PANEL_ALT, padx=14, pady=10,
        ).grid(row=0, column=1, padx=(8, 8), sticky="e")
        self._button(
            footer, "APLICAR", lambda: self._apply_button_mappings(window),
            bg=ACCENT, fg=BG, active_bg="#ff665d", active_fg=BG, padx=20, pady=10,
        ).grid(row=0, column=2, sticky="e")

    def _show_button_menu(self, menu, selector):
        try:
            menu.tk_popup(
                selector.winfo_rootx(),
                selector.winfo_rooty() + selector.winfo_height(),
            )
        finally:
            menu.grab_release()

    def _select_button_action(self, button, action):
        self.button_values[button] = action
        self.button_vars[button].set(f"{BUTTON_ACTION_LABELS[action]}  ▾")
        self.button_touched.add(button)
        self.button_status.configure(
            text=f"Botão {button + 2}: {BUTTON_ACTION_LABELS[action]} pronto para aplicar.",
            fg=ACCENT,
        )

    def _restore_button_defaults(self):
        self.button_values = mancer_ctl.BUTTON_DEFAULTS.copy()
        self.button_touched = set(range(mancer_ctl.BUTTON_COUNT))
        for button, action in enumerate(self.button_values):
            self.button_vars[button].set(f"{BUTTON_ACTION_LABELS[action]}  ▾")
        self.button_status.configure(
            text="Funções originais selecionadas. Aplique para restaurar no mouse.",
            fg=ACCENT,
        )

    def _close_button_mapper(self):
        if self.mapper_window and self.mapper_window.winfo_exists():
            self.mapper_window.destroy()
        self.mapper_window = None

    def _apply_button_mappings(self, _window):
        settings = {
            button: self.button_values[button]
            for button in self.button_touched
        }
        if not settings:
            self.button_status.configure(text="Escolha uma função antes de aplicar.", fg=MUTED)
            return
        effect = self.effect.get()
        try:
            mancer_ctl.validate_button_settings(settings)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                warning = mancer_ctl.apply_effect(
                    mancer_ctl.find_mouse_hidraw(),
                    effect,
                    self.intensity.get() if effect in mancer_ctl.INTENSITY_EFFECTS else None,
                    self.speed.get() if effect in mancer_ctl.SPEED_FIELDS else None,
                    button_settings=settings,
                )
        except (OSError, RuntimeError, ValueError) as exc:
            self.button_status.configure(text=f"Falha ao aplicar: {exc}", fg="#ff665c")
            self._refresh_device()
            return

        applied = ", ".join(
            f"{button + 2}: {BUTTON_ACTION_LABELS[action]}"
            for button, action in sorted(settings.items())
        )
        if warning:
            self.button_status.configure(text=warning, fg="#ffb800")
        else:
            self.button_status.configure(
                text=f"Enviado: {applied}. O clique esquerdo permanece fixo.",
                fg=ACCENT,
            )
        self.button_touched.clear()
        self._refresh_device()

    def _apply_dpi(self, window):
        try:
            settings = {
                stage: int(self.dpi_vars[stage].get())
                for stage in self.dpi_touched
            }
            colors = {
                stage: self.dpi_color_values[stage]
                for stage in self.dpi_color_touched
            }
            if not settings and not colors:
                self.dpi_status.configure(text="Altere o DPI ou a cor antes de aplicar.", fg=MUTED)
                return
            mancer_ctl.validate_dpi_settings(settings)
            mancer_ctl.validate_dpi_colors(colors)
            effect = self.effect.get()
            if colors and effect != "wave":
                effect = "wave"
                self.effect.set(effect)
                self._update_controls()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                warning = mancer_ctl.apply_effect(
                    mancer_ctl.find_mouse_hidraw(),
                    effect,
                    self.intensity.get() if effect in mancer_ctl.INTENSITY_EFFECTS else None,
                    self.speed.get() if effect in mancer_ctl.SPEED_FIELDS else None,
                    settings,
                    colors,
                )
        except (OSError, RuntimeError, ValueError) as exc:
            self.dpi_status.configure(text=f"Falha ao aplicar: {exc}", fg="#ff665c")
            self._refresh_device()
            return

        applied = []
        if settings:
            applied.append(", ".join(f"{stage + 1}: {dpi} DPI" for stage, dpi in sorted(settings.items())))
        if colors:
            applied.append(", ".join(
                f"etapa {stage + 1} {self._format_rgb(color)}"
                for stage, color in sorted(colors.items())
            ))
        if warning:
            self.dpi_status.configure(text=warning, fg="#ffb800")
        else:
            self.dpi_status.configure(
                text=f"Enviado em {EFFECTS[effect][0]}: {'; '.join(applied)}. Confira no mouse; ele não retorna a leitura.",
                fg=ACCENT,
            )
        self.dpi_touched.clear()
        self.dpi_color_touched.clear()
        self._refresh_device()

    def _refresh_device(self):
        nodes = mancer_ctl.find_mouse_hidraw()
        if nodes.get("control") and nodes.get("profile"):
            self.device_label.configure(text="LEAD C1 CONECTADO", fg=ACCENT)
        else:
            self.device_label.configure(text="MOUSE NÃO ENCONTRADO", fg="#ff665c")

    def _apply(self):
        effect = self.effect.get()
        try:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                mancer_ctl.apply_effect(
                    mancer_ctl.find_mouse_hidraw(),
                    effect,
                    self.intensity.get() if effect in mancer_ctl.INTENSITY_EFFECTS else None,
                    self.speed.get() if effect in mancer_ctl.SPEED_FIELDS else None,
                )
        except (OSError, RuntimeError) as exc:
            self.status_label.configure(text=f"Falha ao aplicar: {exc}", fg="#ff665c")
            self._refresh_device()
            return

        self.status_label.configure(
            text=f"{EFFECTS[effect][0]} enviado. Confira a iluminação no mouse.",
            fg=ACCENT,
        )
        self._refresh_device()


def main():
    root = tk.Tk()
    MancerLightingApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
