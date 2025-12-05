#!/usr/bin/env python3
"""
Audio Fixer GUI - графический интерфейс для обработки аудиофайлов.
"""

import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from audio_fixer import process_audio


class CustomButton(tk.Frame):
    """Кастомная кнопка для macOS (tk.Button игнорирует цвета)."""
    
    def __init__(self, parent, text, command, bg="#3a3a4e", fg="#e2e8f0", 
                 hover_bg="#4a4a5e", font=("Helvetica Neue", 10), padx=15, pady=8):
        super().__init__(parent, bg=bg, cursor="hand2")
        
        self.bg = bg
        self.hover_bg = hover_bg
        self.command = command
        self._enabled = True
        
        self.label = tk.Label(
            self, text=text, font=font, bg=bg, fg=fg,
            padx=padx, pady=pady
        )
        self.label.pack()
        
        # Привязываем события
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self.label.bind("<Enter>", self._on_enter)
        self.label.bind("<Leave>", self._on_leave)
        self.label.bind("<Button-1>", self._on_click)
    
    def _on_enter(self, event):
        if self._enabled:
            self.config(bg=self.hover_bg)
            self.label.config(bg=self.hover_bg)
    
    def _on_leave(self, event):
        if self._enabled:
            self.config(bg=self.bg)
            self.label.config(bg=self.bg)
    
    def _on_click(self, event):
        if self._enabled and self.command:
            self.command()
    
    def config(self, **kwargs):
        if "state" in kwargs:
            self._enabled = kwargs["state"] != tk.DISABLED
            if not self._enabled:
                self.label.config(fg="#666666")
            else:
                self.label.config(fg="#e2e8f0")
            del kwargs["state"]
        if "text" in kwargs:
            self.label.config(text=kwargs["text"])
            del kwargs["text"]
        if "bg" in kwargs:
            self.bg = kwargs["bg"]
            self.label.config(bg=kwargs["bg"])
        super().config(**kwargs)


class AudioFixerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Audio Fixer")
        self.root.geometry("520x660")
        self.root.resizable(False, False)
        
        # Цвета
        self.bg_color = "#1e1e2e"
        self.card_color = "#2a2a3e"
        self.accent_color = "#7c3aed"
        self.accent_hover = "#8b5cf6"
        self.text_color = "#e2e8f0"
        self.text_muted = "#94a3b8"
        self.success_color = "#22c55e"
        self.error_color = "#ef4444"
        self.btn_color = "#3a3a4e"
        self.btn_hover = "#4a4a5e"
        
        self.root.configure(bg=self.bg_color)
        
        # Переменные
        self.input_file = tk.StringVar()
        self.output_file = tk.StringVar()
        self.speed_var = tk.DoubleVar(value=1.0)
        self.max_pause_var = tk.DoubleVar(value=0.5)
        self.use_pause_trim = tk.BooleanVar(value=True)
        self.threshold_var = tk.DoubleVar(value=-40.0)
        self.processing = False
        
        self._create_widgets()
        
    def _create_widgets(self):
        # Основной контейнер
        main_frame = tk.Frame(self.root, bg=self.bg_color, padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Заголовок
        title = tk.Label(
            main_frame, 
            text="Audio Fixer", 
            font=("Helvetica Neue", 24, "bold"),
            bg=self.bg_color, 
            fg=self.text_color
        )
        title.pack(pady=(0, 5))
        
        subtitle = tk.Label(
            main_frame,
            text="Ускорение и сокращение пауз",
            font=("Helvetica Neue", 11),
            bg=self.bg_color,
            fg=self.text_muted
        )
        subtitle.pack(pady=(0, 20))
        
        # Карточка с файлами
        file_card = tk.Frame(main_frame, bg=self.card_color, padx=15, pady=15)
        file_card.pack(fill=tk.X, pady=(0, 15))
        
        # Входной файл
        tk.Label(
            file_card, text="Входной файл", 
            font=("Helvetica Neue", 10, "bold"),
            bg=self.card_color, fg=self.text_color
        ).pack(anchor=tk.W)
        
        input_frame = tk.Frame(file_card, bg=self.card_color)
        input_frame.pack(fill=tk.X, pady=(5, 10))
        
        self.input_entry = tk.Entry(
            input_frame, 
            textvariable=self.input_file,
            font=("Menlo", 10),
            bg="#1a1a2e",
            fg=self.text_color,
            insertbackground=self.text_color,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground="#3a3a4e",
            highlightcolor=self.accent_color
        )
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8, padx=(0, 10))
        
        browse_btn = CustomButton(
            input_frame, text="Выбрать", command=self._browse_input,
            bg=self.btn_color, hover_bg=self.btn_hover
        )
        browse_btn.pack(side=tk.RIGHT)
        
        # Выходной файл
        tk.Label(
            file_card, text="Выходной файл", 
            font=("Helvetica Neue", 10, "bold"),
            bg=self.card_color, fg=self.text_color
        ).pack(anchor=tk.W)
        
        output_frame = tk.Frame(file_card, bg=self.card_color)
        output_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.output_entry = tk.Entry(
            output_frame,
            textvariable=self.output_file,
            font=("Menlo", 10),
            bg="#1a1a2e",
            fg=self.text_color,
            insertbackground=self.text_color,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground="#3a3a4e",
            highlightcolor=self.accent_color
        )
        self.output_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8, padx=(0, 10))
        
        save_btn = CustomButton(
            output_frame, text="Сохранить как", command=self._browse_output,
            bg=self.btn_color, hover_bg=self.btn_hover
        )
        save_btn.pack(side=tk.RIGHT)
        
        # Карточка со скоростью
        speed_card = tk.Frame(main_frame, bg=self.card_color, padx=15, pady=15)
        speed_card.pack(fill=tk.X, pady=(0, 15))
        
        speed_header = tk.Frame(speed_card, bg=self.card_color)
        speed_header.pack(fill=tk.X)
        
        tk.Label(
            speed_header, text="Скорость воспроизведения",
            font=("Helvetica Neue", 10, "bold"),
            bg=self.card_color, fg=self.text_color
        ).pack(side=tk.LEFT)
        
        self.speed_label = tk.Label(
            speed_header, text="1.00x",
            font=("Menlo", 12, "bold"),
            bg=self.card_color, fg=self.accent_color
        )
        self.speed_label.pack(side=tk.RIGHT)
        
        # Слайдер скорости
        speed_slider_frame = tk.Frame(speed_card, bg=self.card_color)
        speed_slider_frame.pack(fill=tk.X, pady=(10, 5))
        
        tk.Label(
            speed_slider_frame, text="0.5x",
            font=("Helvetica Neue", 9),
            bg=self.card_color, fg=self.text_muted
        ).pack(side=tk.LEFT)
        
        self.speed_slider = ttk.Scale(
            speed_slider_frame,
            from_=0.5, to=3.0,
            variable=self.speed_var,
            orient=tk.HORIZONTAL,
            command=self._update_speed_label
        )
        self.speed_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
        
        tk.Label(
            speed_slider_frame, text="3.0x",
            font=("Helvetica Neue", 9),
            bg=self.card_color, fg=self.text_muted
        ).pack(side=tk.RIGHT)
        
        # Карточка с паузами
        pause_card = tk.Frame(main_frame, bg=self.card_color, padx=15, pady=15)
        pause_card.pack(fill=tk.X, pady=(0, 15))
        
        pause_header = tk.Frame(pause_card, bg=self.card_color)
        pause_header.pack(fill=tk.X)
        
        self.pause_check = tk.Checkbutton(
            pause_header,
            text="Сокращать паузы",
            font=("Helvetica Neue", 10, "bold"),
            bg=self.card_color, fg=self.text_color,
            activebackground=self.card_color,
            activeforeground=self.text_color,
            selectcolor="#1a1a2e",
            variable=self.use_pause_trim,
            command=self._toggle_pause_controls
        )
        self.pause_check.pack(side=tk.LEFT)
        
        self.pause_value_label = tk.Label(
            pause_header, text="0.50 сек",
            font=("Menlo", 12, "bold"),
            bg=self.card_color, fg=self.accent_color
        )
        self.pause_value_label.pack(side=tk.RIGHT)
        
        # Слайдер паузы
        self.pause_slider_frame = tk.Frame(pause_card, bg=self.card_color)
        self.pause_slider_frame.pack(fill=tk.X, pady=(10, 5))
        
        tk.Label(
            self.pause_slider_frame, text="0.1с",
            font=("Helvetica Neue", 9),
            bg=self.card_color, fg=self.text_muted
        ).pack(side=tk.LEFT)
        
        self.pause_slider = ttk.Scale(
            self.pause_slider_frame,
            from_=0.1, to=2.0,
            variable=self.max_pause_var,
            orient=tk.HORIZONTAL,
            command=self._update_pause_label
        )
        self.pause_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
        
        tk.Label(
            self.pause_slider_frame, text="2.0с",
            font=("Helvetica Neue", 9),
            bg=self.card_color, fg=self.text_muted
        ).pack(side=tk.RIGHT)
        
        # Порог тишины
        self.threshold_frame = tk.Frame(pause_card, bg=self.card_color)
        self.threshold_frame.pack(fill=tk.X, pady=(10, 0))
        
        tk.Label(
            self.threshold_frame, text="Порог тишины:",
            font=("Helvetica Neue", 9),
            bg=self.card_color, fg=self.text_muted
        ).pack(side=tk.LEFT)
        
        self.threshold_label = tk.Label(
            self.threshold_frame, text="-40 дБ",
            font=("Menlo", 9),
            bg=self.card_color, fg=self.text_muted
        )
        self.threshold_label.pack(side=tk.RIGHT)
        
        self.threshold_slider = ttk.Scale(
            self.threshold_frame,
            from_=-60, to=-20,
            variable=self.threshold_var,
            orient=tk.HORIZONTAL,
            command=self._update_threshold_label
        )
        self.threshold_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
        
        # Кнопка обработки
        self.process_btn = CustomButton(
            main_frame, text="Обработать", command=self._start_processing,
            bg=self.accent_color, hover_bg=self.accent_hover, fg="white",
            font=("Helvetica Neue", 13, "bold"), padx=20, pady=12
        )
        self.process_btn.pack(fill=tk.X, pady=(5, 10))
        
        # Статус
        self.status_label = tk.Label(
            main_frame,
            text="",
            font=("Helvetica Neue", 10),
            bg=self.bg_color,
            fg=self.text_muted
        )
        self.status_label.pack()
        
        # Прогресс
        self.progress = ttk.Progressbar(
            main_frame,
            mode='indeterminate',
            length=200
        )
        
    def _update_output_filename(self):
        """Обновляет имя выходного файла с учётом настроек."""
        input_path = self.input_file.get()
        if not input_path:
            return
        
        path = Path(input_path)
        suffix = "_processed"
        
        if self.use_pause_trim.get():
            pause_val = round(self.max_pause_var.get(), 2)
            suffix += f"_pause{pause_val}s"
        
        output = path.parent / f"{path.stem}{suffix}.wav"
        self.output_file.set(str(output))
    
    def _browse_input(self):
        filetypes = [
            ("Аудио файлы", "*.mp3 *.wav *.flac *.ogg *.m4a *.aac"),
            ("MP3", "*.mp3"),
            ("WAV", "*.wav"),
            ("Все файлы", "*.*")
        ]
        filename = filedialog.askopenfilename(filetypes=filetypes)
        if filename:
            self.input_file.set(filename)
            self._update_output_filename()
    
    def _browse_output(self):
        filetypes = [
            ("WAV", "*.wav"),
            ("FLAC", "*.flac"),
            ("Все файлы", "*.*")
        ]
        filename = filedialog.asksaveasfilename(
            defaultextension=".wav",
            filetypes=filetypes
        )
        if filename:
            self.output_file.set(filename)
    
    def _update_speed_label(self, *args):
        value = round(self.speed_var.get(), 2)
        self.speed_label.config(text=f"{value:.2f}x")
    
    def _update_pause_label(self, *args):
        value = round(self.max_pause_var.get(), 2)
        self.pause_value_label.config(text=f"{value:.2f} сек")
        self._update_output_filename()
    
    def _update_threshold_label(self, *args):
        value = int(self.threshold_var.get())
        self.threshold_label.config(text=f"{value} дБ")
    
    def _toggle_pause_controls(self):
        state = tk.NORMAL if self.use_pause_trim.get() else tk.DISABLED
        self.pause_slider.config(state=state)
        self.threshold_slider.config(state=state)
        
        color = self.accent_color if self.use_pause_trim.get() else self.text_muted
        self.pause_value_label.config(fg=color)
        self._update_output_filename()
    
    def _start_processing(self):
        if self.processing:
            return
            
        # Валидация
        if not self.input_file.get():
            messagebox.showerror("Ошибка", "Выберите входной файл")
            return
        
        if not os.path.exists(self.input_file.get()):
            messagebox.showerror("Ошибка", "Входной файл не найден")
            return
        
        if not self.output_file.get():
            messagebox.showerror("Ошибка", "Укажите выходной файл")
            return
        
        self.processing = True
        self.process_btn.config(state=tk.DISABLED, text="Обработка...")
        self.status_label.config(text="Обработка аудио...", fg=self.text_muted)
        self.progress.pack(pady=(10, 0))
        self.progress.start(10)
        
        # Запускаем в отдельном потоке
        thread = threading.Thread(target=self._process_audio)
        thread.daemon = True
        thread.start()
    
    def _process_audio(self):
        try:
            speed = round(self.speed_var.get(), 2)
            max_pause = round(self.max_pause_var.get(), 2) if self.use_pause_trim.get() else None
            threshold = int(self.threshold_var.get())
            
            result = process_audio(
                self.input_file.get(),
                self.output_file.get(),
                speed_factor=speed,
                max_silence=max_pause,
                silence_threshold_db=threshold
            )
            
            self.root.after(0, lambda: self._on_success(result))
            
        except Exception as e:
            self.root.after(0, lambda: self._on_error(str(e)))
    
    def _on_success(self, result):
        self.processing = False
        self.progress.stop()
        self.progress.pack_forget()
        self.process_btn.config(state=tk.NORMAL, text="Обработать")
        
        orig = result['original_duration']
        final = result['final_duration']
        saved = orig - final
        percent = (saved / orig) * 100 if orig > 0 else 0
        
        self.status_label.config(
            text=f"Готово! {orig:.1f}с -> {final:.1f}с (сэкономлено {saved:.1f}с / {percent:.0f}%)",
            fg=self.success_color
        )
        
        messagebox.showinfo(
            "Успех",
            f"Файл обработан!\n\n"
            f"Исходная длительность: {orig:.2f} сек\n"
            f"Итоговая длительность: {final:.2f} сек\n"
            f"Сэкономлено: {saved:.2f} сек ({percent:.1f}%)\n\n"
            f"Сохранено: {self.output_file.get()}"
        )
    
    def _on_error(self, error_msg):
        self.processing = False
        self.progress.stop()
        self.progress.pack_forget()
        self.process_btn.config(state=tk.NORMAL, text="Обработать")
        self.status_label.config(text=f"Ошибка: {error_msg}", fg=self.error_color)
        messagebox.showerror("Ошибка", f"Не удалось обработать файл:\n{error_msg}")


def main():
    root = tk.Tk()
    
    # Стиль для ttk виджетов
    style = ttk.Style()
    style.theme_use('clam')
    style.configure("TScale", background="#2a2a3e", troughcolor="#1a1a2e")
    style.configure("TProgressbar", troughcolor="#1a1a2e", background="#7c3aed")
    
    app = AudioFixerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
