#!/usr/bin/env python3
"""Desktop controls for confirmed Mancer Lead C1 lighting profiles."""

import contextlib
import io
import tkinter as tk

import mancer_ctl


BG = "#050605"
PANEL = "#0b0d0b"
LINE = "#252a25"
TEXT = "#e5ebe5"
MUTED = "#858d85"
ACCENT = "#c6ff4a"
FONT = "DejaVu Sans Mono"

EFFECTS = {
    "off": ("Apagado", "Apaga a iluminação"),
    "standard": ("Fixo", "Brilho constante"),
    "breathing-dpi": ("Pulsação DPI", "Luz pulsante"),
    "cycle-breathing": ("Ciclo de cores", "Alterna as cores"),
    "neon": ("Neon", "Efeito Neon"),
    "wave": ("Wave", "Efeito Wave"),
}


class MancerLightingApp:
    def __init__(self, root):
        self.root = root
        self.effect = tk.StringVar(value="standard")
        self.intensity = tk.IntVar(value=255)
        self.speed = tk.StringVar(value="medium")
        self.effect_buttons = {}
        self.speed_buttons = {}

        root.title("Mancer Light Control")
        root.geometry("840x600")
        root.minsize(740, 560)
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

    def _build(self):
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        header = tk.Frame(self.root, bg=BG, padx=28, pady=24)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        self._label(header, "MANCER / LEAD C1", size=19, weight="bold").grid(
            row=0, column=0, sticky="w"
        )
        self._label(header, "CONTROLE DE ILUMINAÇÃO", size=9, color=MUTED).grid(
            row=1, column=0, sticky="w", pady=(5, 0)
        )
        self.device_label = self._label(header, "Procurando mouse…", size=9, color=MUTED)
        self.device_label.grid(row=0, column=1, rowspan=2, sticky="e")

        body = tk.Frame(self.root, bg=BG, padx=28, pady=2)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, minsize=245)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self._build_effects(body)
        self._build_controls(body)

        footer = tk.Frame(self.root, bg=BG, padx=28, pady=18)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        tk.Frame(footer, bg=LINE, height=1).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self.status_label = self._label(footer, "Selecione um modo e aplique.", size=9, color=MUTED)
        self.status_label.grid(row=1, column=0, sticky="w")
        self.apply_button = tk.Button(
            footer,
            text="APLICAR",
            command=self._apply,
            bg=ACCENT,
            fg=BG,
            activebackground="#d9ff85",
            activeforeground=BG,
            relief="flat",
            bd=0,
            padx=24,
            pady=10,
            cursor="hand2",
            font=(FONT, 10, "bold"),
        )
        self.apply_button.grid(row=1, column=1, sticky="e")

    def _build_effects(self, parent):
        panel = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        panel.grid_columnconfigure(0, weight=1)
        self._label(panel, "EFEITO", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w", padx=18, pady=(18, 12)
        )

        for row, (key, (name, description)) in enumerate(EFFECTS.items(), start=1):
            button = tk.Button(
                panel,
                text=name,
                command=lambda effect=key: self._select_effect(effect),
                anchor="w",
                justify="left",
                bg=PANEL,
                fg=TEXT,
                activebackground="#151a14",
                activeforeground=ACCENT,
                relief="flat",
                bd=0,
                padx=18,
                pady=8,
                cursor="hand2",
                font=(FONT, 10),
            )
            button.grid(row=row, column=0, sticky="ew", padx=8, pady=2)
            self.effect_buttons[key] = button

        self._label(
            panel,
            "Modos confirmados no mouse físico",
            size=8,
            color=MUTED,
            wraplength=200,
            justify="left",
        ).grid(row=7, column=0, sticky="w", padx=18, pady=(16, 18))

    def _build_controls(self, parent):
        panel = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)

        self._label(panel, "AJUSTES", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w", padx=22, pady=(18, 16)
        )

        self.effect_title = self._label(panel, "Fixo", size=22, weight="bold")
        self.effect_title.grid(row=1, column=0, sticky="w", padx=22)

        self.status_canvas = tk.Canvas(panel, height=42, bg=PANEL, highlightthickness=0)
        self.status_canvas.grid(row=2, column=0, sticky="ew", padx=22, pady=(12, 18))

        self.intensity_section = tk.Frame(panel, bg=PANEL)
        self.intensity_section.grid(row=3, column=0, sticky="ew", padx=22, pady=(0, 18))
        self.intensity_section.grid_columnconfigure(0, weight=1)
        self._label(self.intensity_section, "INTENSIDADE", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w"
        )
        self.intensity_value = self._label(self.intensity_section, "255", size=10, color=ACCENT, weight="bold")
        self.intensity_value.grid(row=0, column=1, sticky="e")
        self.intensity_scale = tk.Canvas(
            self.intensity_section,
            height=32,
            bg=PANEL,
            highlightthickness=0,
            takefocus=True,
            cursor="hand2",
        )
        self.intensity_scale.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(7, 0))
        self.intensity_scale.bind("<Configure>", lambda _event: self._draw_intensity())
        self.intensity_scale.bind("<Button-1>", self._set_intensity_from_event)
        self.intensity_scale.bind("<B1-Motion>", self._set_intensity_from_event)
        self.intensity_scale.bind("<Left>", lambda _event: self._change_intensity(-1))
        self.intensity_scale.bind("<Right>", lambda _event: self._change_intensity(1))
        self.intensity_scale.bind("<Home>", lambda _event: self._set_intensity(0))
        self.intensity_scale.bind("<End>", lambda _event: self._set_intensity(255))

        self.speed_section = tk.Frame(panel, bg=PANEL)
        self.speed_section.grid(row=4, column=0, sticky="ew", padx=22, pady=(0, 18))
        self.speed_section.grid_columnconfigure(0, weight=1)
        self._label(self.speed_section, "VELOCIDADE", size=9, color=MUTED, weight="bold").grid(
            row=0, column=0, sticky="w"
        )
        speed_row = tk.Frame(self.speed_section, bg=PANEL)
        speed_row.grid(row=1, column=0, sticky="ew", pady=(9, 0))
        for index, speed in enumerate(("slow", "medium", "fast")):
            speed_button = tk.Button(
                speed_row,
                text={"slow": "Lenta", "medium": "Média", "fast": "Rápida"}[speed],
                command=lambda value=speed: self._select_speed(value),
                relief="flat",
                bd=0,
                padx=12,
                pady=8,
                bg=BG,
                fg=MUTED,
                activebackground="#151a14",
                activeforeground=ACCENT,
                cursor="hand2",
                font=(FONT, 9),
            )
            speed_button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 6, 0))
            speed_row.grid_columnconfigure(index, weight=1)
            self.speed_buttons[speed] = speed_button

        self.color_note = self._label(
            panel,
            "A cor personalizada não é enviada pelo protocolo capturado.",
            size=9,
            color=MUTED,
            wraplength=420,
            justify="left",
        )
        self.color_note.grid(row=5, column=0, sticky="w", padx=22, pady=(8, 0))

    def _select_effect(self, effect):
        self.effect.set(effect)
        self._update_controls()

    def _select_speed(self, speed):
        self.speed.set(speed)
        self._update_controls()

    def _set_intensity(self, value):
        if self.effect.get() not in mancer_ctl.INTENSITY_EFFECTS:
            return
        self.intensity.set(max(0, min(255, int(value))))
        self.intensity_value.configure(text=str(self.intensity.get()))
        self._draw_intensity()
        self._draw_status()

    def _change_intensity(self, delta):
        if self.effect.get() in mancer_ctl.INTENSITY_EFFECTS:
            self._set_intensity(self.intensity.get() + delta * 5)
        return "break"

    def _set_intensity_from_event(self, event):
        if self.effect.get() not in mancer_ctl.INTENSITY_EFFECTS:
            return
        width = max(1, self.intensity_scale.winfo_width() - 16)
        value = round((event.x - 8) * 255 / width)
        self.intensity_scale.focus_set()
        self._set_intensity(value)

    def _draw_intensity(self):
        canvas = self.intensity_scale
        canvas.delete("all")
        width = max(1, canvas.winfo_width() - 16)
        enabled = self.effect.get() in mancer_ctl.INTENSITY_EFFECTS
        x0, x1 = 8, width + 8
        y = 15
        color = ACCENT if enabled else LINE
        canvas.create_rectangle(x0, y - 2, x1, y + 2, fill=LINE, outline="")
        if enabled:
            filled = x0 + round(width * self.intensity.get() / 255)
            canvas.create_rectangle(x0, y - 2, filled, y + 2, fill=ACCENT, outline="")
            canvas.create_rectangle(filled - 5, y - 7, filled + 5, y + 7, fill=ACCENT, outline="")
        else:
            canvas.create_rectangle(x0, y - 2, x1, y + 2, fill=color, outline="")

    def _update_controls(self):
        effect = self.effect.get()
        name, description = EFFECTS[effect]
        self.effect_title.configure(text=name)
        for key, button in self.effect_buttons.items():
            selected = key == effect
            button.configure(
                fg=ACCENT if selected else TEXT,
                bg="#151a14" if selected else PANEL,
                font=(FONT, 10, "bold" if selected else "normal"),
            )

        has_intensity = effect in mancer_ctl.INTENSITY_EFFECTS
        has_speed = effect in mancer_ctl.SPEED_FIELDS
        self.intensity_value.configure(fg=ACCENT if has_intensity else MUTED)
        self._draw_intensity()
        for speed, button in self.speed_buttons.items():
            selected = self.speed.get() == speed
            button.configure(
                fg=ACCENT if selected and has_speed else MUTED,
                bg="#151a14" if selected and has_speed else BG,
                state="normal" if has_speed else "disabled",
            )
        self.color_note.configure(
            text=f"{description}. Cor personalizada não foi encontrada nos relatórios."
        )
        self._draw_status()

    def _draw_status(self):
        canvas = self.status_canvas
        canvas.delete("all")
        canvas.update_idletasks()
        width = max(canvas.winfo_width(), 300)
        has_intensity = self.effect.get() in mancer_ctl.INTENSITY_EFFECTS
        value = self.intensity.get() if has_intensity else 255
        canvas.create_rectangle(0, 18, width, 30, fill=LINE, outline="")
        lit = round((width - 2) * value / 255)
        if self.effect.get() != "off" and lit > 0:
            canvas.create_rectangle(1, 19, lit, 29, fill=ACCENT, outline="")
        canvas.create_text(
            0,
            2,
            anchor="nw",
            text="PRÉVIA  /  LED APAGADO" if self.effect.get() == "off" else (
                f"PRÉVIA  /  BRILHO  {value:03d} / 255"
                if has_intensity else "PRÉVIA  /  EFEITO ATIVO"
            ),
            fill=MUTED if self.effect.get() == "off" else ACCENT,
            font=(FONT, 8, "bold"),
        )

    def _refresh_device(self):
        nodes = mancer_ctl.find_mouse_hidraw()
        if nodes.get("control") and nodes.get("profile"):
            self.device_label.configure(text="LEAD C1 CONECTADO", fg=ACCENT)
        else:
            self.device_label.configure(text="MOUSE NÃO ENCONTRADO", fg="#ff665c")

    def _apply(self):
        try:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                mancer_ctl.apply_effect(
                    mancer_ctl.find_mouse_hidraw(),
                    self.effect.get(),
                    self.intensity.get() if self.effect.get() in mancer_ctl.INTENSITY_EFFECTS else None,
                    self.speed.get() if self.effect.get() in mancer_ctl.SPEED_FIELDS else None,
                )
        except (OSError, RuntimeError) as exc:
            self.status_label.configure(text=f"Falha ao aplicar: {exc}", fg="#ff665c")
            self._refresh_device()
            return

        self.status_label.configure(
            text=f"{EFFECTS[self.effect.get()][0]} aplicado; 5 relatórios enviados.",
            fg=ACCENT,
        )
        self._refresh_device()


def main():
    root = tk.Tk()
    MancerLightingApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
