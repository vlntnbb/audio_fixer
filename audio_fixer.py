#!/usr/bin/env python3
"""
Audio Fixer - инструмент для обработки аудиофайлов.

Возможности:
- Изменение скорости воспроизведения (0.5x - 3x)
- Автоматическое сокращение пауз между словами
"""

import argparse
import os
import sys
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, List, Tuple, Dict

from pydub import AudioSegment
from pydub.silence import detect_silence


def detect_silence_regions(audio: AudioSegment, 
                           silence_threshold_db: float = -40.0,
                           min_silence_duration: int = 100) -> List[Tuple[int, int]]:
    """
    Обнаруживает регионы тишины в аудио.
    
    Args:
        audio: AudioSegment объект
        silence_threshold_db: Порог тишины в дБ
        min_silence_duration: Минимальная длительность паузы в мс
    
    Returns:
        Список кортежей (start_ms, end_ms) для каждого региона тишины
    """
    # pydub detect_silence возвращает список [start_ms, end_ms]
    silence_ranges = detect_silence(
        audio, 
        min_silence_len=min_silence_duration,
        silence_thresh=silence_threshold_db
    )
    return silence_ranges


def trim_silences(audio: AudioSegment, 
                  max_silence_duration_ms: int,
                  silence_threshold_db: float = -40.0,
                  min_silence_duration_ms: int = 100) -> AudioSegment:
    """
    Сокращает паузы в аудио до заданного максимума.
    
    Args:
        audio: AudioSegment объект
        max_silence_duration_ms: Максимальная длительность паузы в мс
        silence_threshold_db: Порог тишины в дБ
        min_silence_duration_ms: Минимальная длительность для обнаружения паузы
    
    Returns:
        Обработанное аудио с сокращёнными паузами
    """
    silence_regions = detect_silence_regions(
        audio, silence_threshold_db, min_silence_duration_ms
    )
    
    if not silence_regions:
        return audio
    
    # Строим новое аудио с сокращёнными паузами
    result = AudioSegment.empty()
    prev_end = 0
    
    for start, end in silence_regions:
        # Добавляем звук до паузы
        if start > prev_end:
            result += audio[prev_end:start]
        
        # Определяем длину паузы
        silence_length = end - start
        
        if silence_length > max_silence_duration_ms:
            # Сокращаем паузу до максимума
            # Берём начало и конец паузы, чтобы сохранить естественность
            half_max = max_silence_duration_ms // 2
            result += audio[start:start + half_max]
            result += audio[end - half_max:end]
        else:
            # Оставляем паузу как есть
            result += audio[start:end]
        
        prev_end = end
    
    # Добавляем остаток аудио
    if prev_end < len(audio):
        result += audio[prev_end:]
    
    return result


def _build_atempo_filter(speed_factor: float) -> str:
    """
    Строит цепочку фильтров atempo для ffmpeg.
    
    atempo поддерживает значения от 0.5 до 100.0,
    но для качества лучше использовать цепочку фильтров.
    """
    filters = []
    
    # Для ускорения > 2.0 применяем несколько фильтров
    remaining = speed_factor
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    
    # Для замедления < 0.5 применяем несколько фильтров
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    
    # Добавляем оставшееся значение
    if remaining != 1.0:
        filters.append(f"atempo={remaining}")
    
    return ",".join(filters) if filters else "atempo=1.0"


def change_speed(audio: AudioSegment, speed_factor: float) -> AudioSegment:
    """
    Изменяет скорость воспроизведения аудио без изменения тона.
    
    Использует ffmpeg с фильтром atempo для time-stretching.
    
    Args:
        audio: AudioSegment объект
        speed_factor: Коэффициент скорости (0.5 = в 2 раза медленнее, 2.0 = в 2 раза быстрее)
    
    Returns:
        Аудио с изменённой скоростью (тон сохранён)
    """
    if speed_factor == 1.0:
        return audio
    
    # Создаём временные файлы
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as input_tmp:
        input_path = input_tmp.name
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as output_tmp:
        output_path = output_tmp.name
    
    try:
        # Сохраняем аудио во временный файл
        audio.export(input_path, format='wav')
        
        # Строим фильтр atempo
        atempo_filter = _build_atempo_filter(speed_factor)
        
        # Вызываем ffmpeg
        cmd = [
            'ffmpeg', '-y',
            '-i', input_path,
            '-filter:a', atempo_filter,
            '-vn',  # без видео
            output_path
        ]
        
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg error: {result.stderr}")
        
        # Загружаем результат
        return AudioSegment.from_file(output_path, format='wav')
        
    finally:
        # Удаляем временные файлы
        if os.path.exists(input_path):
            os.unlink(input_path)
        if os.path.exists(output_path):
            os.unlink(output_path)


def process_audio(input_path: str, output_path: str,
                  speed_factor: float = 1.0,
                  max_silence: Optional[float] = None,
                  silence_threshold_db: float = -40.0) -> Dict:
    """
    Обрабатывает аудиофайл.
    
    Args:
        input_path: Путь к входному файлу
        output_path: Путь к выходному файлу
        speed_factor: Коэффициент скорости (0.5 - 3.0)
        max_silence: Максимальная длительность паузы в секундах (None = не обрабатывать)
        silence_threshold_db: Порог тишины в дБ
    
    Returns:
        Словарь с информацией об обработке
    """
    # Проверка параметров
    if not 0.5 <= speed_factor <= 3.0:
        raise ValueError("Коэффициент скорости должен быть в диапазоне 0.5 - 3.0")
    
    if max_silence is not None and max_silence <= 0:
        raise ValueError("Максимальная длительность паузы должна быть положительной")
    
    # Загружаем аудио
    print(f"Загрузка файла: {input_path}")
    audio = AudioSegment.from_file(input_path)
    
    original_duration = len(audio) / 1000.0  # в секундах
    print(f"Длительность: {original_duration:.2f} сек, частота: {audio.frame_rate} Hz")
    
    # Сокращаем паузы (если нужно)
    if max_silence is not None:
        print(f"Сокращение пауз до {max_silence} сек...")
        max_silence_ms = int(max_silence * 1000)
        audio = trim_silences(audio, max_silence_ms, silence_threshold_db)
        after_trim_duration = len(audio) / 1000.0
        print(f"Длительность после сокращения пауз: {after_trim_duration:.2f} сек")
    
    # Изменяем скорость (если нужно)
    if speed_factor != 1.0:
        print(f"Изменение скорости: {speed_factor}x...")
        audio = change_speed(audio, speed_factor)
    
    final_duration = len(audio) / 1000.0
    
    # Определяем формат по расширению
    output_format = Path(output_path).suffix.lower().lstrip('.')
    if output_format == 'mp3':
        output_format = 'mp3'
    elif output_format in ('wav', 'wave'):
        output_format = 'wav'
    elif output_format == 'flac':
        output_format = 'flac'
    elif output_format == 'ogg':
        output_format = 'ogg'
    else:
        output_format = 'wav'
    
    # Сохраняем результат
    print(f"Сохранение: {output_path}")
    audio.export(output_path, format=output_format)
    
    return {
        "original_duration": original_duration,
        "final_duration": final_duration,
        "speed_factor": speed_factor,
        "max_silence": max_silence
    }


def main():
    parser = argparse.ArgumentParser(
        description="Audio Fixer - обработка аудиофайлов (ускорение и сокращение пауз)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  %(prog)s input.mp3 -o output.mp3 -s 1.5
      Ускорить аудио в 1.5 раза
  
  %(prog)s input.wav -o output.wav -p 0.3
      Сократить паузы до максимум 0.3 секунды
  
  %(prog)s input.mp3 -o output.mp3 -s 1.25 -p 0.5
      Ускорить в 1.25 раза и сократить паузы до 0.5 секунды
        """
    )
    
    parser.add_argument("input", help="Входной аудиофайл")
    parser.add_argument("-o", "--output", help="Выходной аудиофайл (по умолчанию: input_processed.wav)")
    parser.add_argument(
        "-s", "--speed", 
        type=float, 
        default=1.0,
        help="Коэффициент скорости от 0.5 до 3.0 (по умолчанию: 1.0)"
    )
    parser.add_argument(
        "-p", "--max-pause",
        type=float,
        default=None,
        help="Максимальная длительность паузы в секундах"
    )
    parser.add_argument(
        "-t", "--threshold",
        type=float,
        default=-40.0,
        help="Порог тишины в дБ (по умолчанию: -40)"
    )
    
    args = parser.parse_args()
    
    # Проверяем входной файл
    if not os.path.exists(args.input):
        print(f"Ошибка: файл не найден: {args.input}", file=sys.stderr)
        sys.exit(1)
    
    # Определяем выходной файл
    if args.output:
        output_path = args.output
    else:
        input_path = Path(args.input)
        output_path = str(input_path.parent / f"{input_path.stem}_processed.wav")
    
    # Проверяем параметры
    if not 0.5 <= args.speed <= 3.0:
        print("Ошибка: скорость должна быть в диапазоне 0.5 - 3.0", file=sys.stderr)
        sys.exit(1)
    
    if args.max_pause is not None and args.max_pause <= 0:
        print("Ошибка: максимальная длительность паузы должна быть положительной", file=sys.stderr)
        sys.exit(1)
    
    try:
        result = process_audio(
            args.input,
            output_path,
            speed_factor=args.speed,
            max_silence=args.max_pause,
            silence_threshold_db=args.threshold
        )
        
        print("\n--- Результат ---")
        print(f"Исходная длительность: {result['original_duration']:.2f} сек")
        print(f"Итоговая длительность: {result['final_duration']:.2f} сек")
        print(f"Скорость: {result['speed_factor']}x")
        if result['max_silence']:
            print(f"Макс. пауза: {result['max_silence']} сек")
        print(f"Файл сохранён: {output_path}")
        
    except Exception as e:
        print(f"Ошибка обработки: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
