#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UnrealProjectCleaner - Утилита для очистки временных файлов проектов Unreal Engine
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Tuple, Optional
import humanize
import webbrowser


class ItemType:
    """Типы элементов для удаления"""
    BINARIES = "Binaries"
    DERIVED_DATA_CACHE = "DerivedDataCache"
    INTERMEDIATE = "Intermediate"
    SAVED = "Saved"
    BUILD = "Build"
    VISUAL_STUDIO = ".vs"
    SOLUTION_FILES = "Solution Files (*.sln, *.vcxproj, *.filters)"
    
    ALL_TYPES = [
        BINARIES,
        DERIVED_DATA_CACHE,
        INTERMEDIATE,
        SAVED,
        BUILD,
        VISUAL_STUDIO,
        SOLUTION_FILES,
    ]


class ScanResult:
    """Результат сканирования для одного элемента"""
    def __init__(self, path: Path, item_type: str, size: int):
        self.path = path
        self.item_type = item_type
        self.size = size


class UnrealProjectCleaner:
    def __init__(self, root):
        self.root = root
        self.root.title("UnrealProjectCleaner")
        self.root.geometry("900x700")
        
        # Переменные состояния
        self.scan_results: List[ScanResult] = []
        self.selected_directory: Optional[Path] = None
        self.is_scanning = False
        self.is_deleting = False
        self.delete_cancelled = False
        
        # Переменные для чекбоксов
        self.checkbox_vars: Dict[str, tk.BooleanVar] = {}
        for item_type in ItemType.ALL_TYPES:
            self.checkbox_vars[item_type] = tk.BooleanVar(value=True)
        
        self.setup_ui()
    
    def setup_ui(self):
        """Создание интерфейса"""
        # Основной фрейм
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Настройка весов для растягивания
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(3, weight=1)
        
        # Выбор директории
        ttk.Label(main_frame, text="Директория проекта:").grid(
            row=0, column=0, sticky=tk.W, pady=5
        )
        self.dir_var = tk.StringVar(value="Не выбрана")
        ttk.Label(main_frame, textvariable=self.dir_var, anchor=tk.W).grid(
            row=0, column=1, sticky=(tk.W, tk.E), padx=5
        )
        ttk.Button(main_frame, text="Выбрать папку", command=self.select_directory).grid(
            row=0, column=2, padx=5
        )
        
        # Кнопка сканирования
        self.scan_button = ttk.Button(
            main_frame, text="Сканировать", command=self.start_scan, state=tk.DISABLED
        )
        self.scan_button.grid(row=1, column=0, columnspan=3, pady=10)
        
        # Прогресс сканирования
        self.scan_progress_var = tk.StringVar(value="")
        self.scan_progress_label = ttk.Label(
            main_frame, textvariable=self.scan_progress_var
        )
        self.scan_progress_label.grid(row=2, column=0, columnspan=3, pady=5)
        
        # Прогресс-бар сканирования
        self.scan_progress_bar = ttk.Progressbar(
            main_frame, mode='indeterminate'
        )
        self.scan_progress_bar.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Результаты сканирования
        results_frame = ttk.LabelFrame(main_frame, text="Результаты сканирования", padding="5")
        results_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)
        
        # Treeview с результатами
        tree_frame = ttk.Frame(results_frame)
        tree_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        
        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        self.tree = ttk.Treeview(
            tree_frame, columns=("size",), show="tree headings", height=10,
            yscrollcommand=scrollbar.set
        )
        self.tree.heading("#0", text="Тип элемента")
        self.tree.heading("size", text="Размер")
        self.tree.column("#0", width=300)
        self.tree.column("size", width=150)
        self.tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.config(command=self.tree.yview)
        
        # Чекбоксы для выбора типов
        checkboxes_frame = ttk.Frame(results_frame)
        checkboxes_frame.grid(row=1, column=0, sticky=tk.W, pady=5)
        
        for item_type in ItemType.ALL_TYPES:
            cb = ttk.Checkbutton(
                checkboxes_frame,
                text=item_type,
                variable=self.checkbox_vars[item_type],
                command=self.update_tree_display
            )
            cb.pack(side=tk.LEFT, padx=5)
        
        # Общий размер
        self.total_size_var = tk.StringVar(value="Общий размер: 0 B")
        ttk.Label(results_frame, textvariable=self.total_size_var, font=("Arial", 10, "bold")).grid(
            row=2, column=0, pady=5
        )
        
        # Кнопки действий
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.grid(row=5, column=0, columnspan=3, pady=10)
        
        self.delete_button = ttk.Button(
            buttons_frame,
            text="Удалить",
            command=self.start_deletion,
            state=tk.DISABLED
        )
        self.delete_button.pack(side=tk.LEFT, padx=5)
        
        self.cancel_button = ttk.Button(
            buttons_frame,
            text="Отмена",
            command=self.cancel_operation,
            state=tk.DISABLED
        )
        self.cancel_button.pack(side=tk.LEFT, padx=5)
        
        # Прогресс удаления
        self.delete_progress_var = tk.StringVar(value="")
        self.delete_progress_label = ttk.Label(
            main_frame, textvariable=self.delete_progress_var
        )
        self.delete_progress_label.grid(row=6, column=0, columnspan=3, pady=5)
        
        self.delete_progress_bar = ttk.Progressbar(
            main_frame, mode='determinate'
        )
        self.delete_progress_bar.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Информация об авторе
        author_frame = ttk.Separator(main_frame, orient='horizontal')
        author_frame.grid(row=8, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(15, 5))
        
        author_info_frame = ttk.Frame(main_frame)
        author_info_frame.grid(row=9, column=0, columnspan=3, pady=5)
        
        ttk.Label(author_info_frame, text="@RomanCG", font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        
        github_link = ttk.Label(
            author_info_frame, 
            text="GitHub",
            font=("Arial", 9, "underline"),
            foreground="blue",
            cursor="hand2"
        )
        github_link.pack(side=tk.LEFT, padx=(10, 0))
        github_link.bind("<Button-1>", lambda e: webbrowser.open("https://github.com/ziroma4-droid"))
        
        behance_link = ttk.Label(
            author_info_frame,
            text="Behance",
            font=("Arial", 9, "underline"),
            foreground="blue",
            cursor="hand2"
        )
        behance_link.pack(side=tk.LEFT, padx=(10, 0))
        behance_link.bind("<Button-1>", lambda e: webbrowser.open("https://www.behance.net/Romancg62fe"))
    
    def select_directory(self):
        """Выбор директории для сканирования"""
        directory = filedialog.askdirectory(title="Выберите папку проекта Unreal Engine")
        if directory:
            self.selected_directory = Path(directory)
            self.dir_var.set(str(self.selected_directory))
            self.scan_button.config(state=tk.NORMAL)
            self.clear_results()
    
    def clear_results(self):
        """Очистка результатов предыдущего сканирования"""
        self.scan_results.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.total_size_var.set("Общий размер: 0 B")
        self.delete_button.config(state=tk.DISABLED)
    
    def start_scan(self):
        """Запуск сканирования в отдельном потоке"""
        if not self.selected_directory or not self.selected_directory.exists():
            messagebox.showerror("Ошибка", "Пожалуйста, выберите существующую директорию")
            return
        
        if self.is_scanning:
            return
        
        self.is_scanning = True
        self.scan_button.config(state=tk.DISABLED)
        self.scan_progress_var.set("Сканирование...")
        self.scan_progress_bar.start()
        self.clear_results()
        
        # Запуск в отдельном потоке
        thread = threading.Thread(target=self.scan_directory, daemon=True)
        thread.start()
    
    def scan_directory(self):
        """Рекурсивное сканирование директории"""
        try:
            results = []
            
            # Сканирование рекурсивно
            for root, dirs, files in os.walk(self.selected_directory):
                root_path = Path(root)
                rel_path = root_path.relative_to(self.selected_directory)
                
                # Проверка каждой директории
                for dir_name in dirs[:]:  # Копируем список для безопасной модификации
                    dir_path = root_path / dir_name
                    
                    # Binaries
                    if dir_name == "Binaries":
                        # Проверяем, не находится ли это в плагине с исходниками
                        if not self.has_plugin_source(dir_path):
                            # Проверяем, что это действительно UE Binaries
                            if self.is_unreal_binaries(dir_path):
                                size = self.get_directory_size(dir_path)
                                results.append(ScanResult(dir_path, ItemType.BINARIES, size))
                        dirs.remove(dir_name)  # Не заходим внутрь
                    
                    # DerivedDataCache
                    elif dir_name == "DerivedDataCache":
                        # Проверяем, что это действительно UE DerivedDataCache
                        if self.is_unreal_derived_data_cache(dir_path):
                            size = self.get_directory_size(dir_path)
                            results.append(ScanResult(dir_path, ItemType.DERIVED_DATA_CACHE, size))
                        dirs.remove(dir_name)
                    
                    # Intermediate
                    elif dir_name == "Intermediate":
                        # Проверяем, что это действительно UE Intermediate
                        if self.is_unreal_intermediate(dir_path):
                            size = self.get_directory_size(dir_path)
                            results.append(ScanResult(dir_path, ItemType.INTERMEDIATE, size))
                        dirs.remove(dir_name)
                    
                    # Saved
                    elif dir_name == "Saved":
                        # Проверяем, что это действительно UE Saved
                        if self.is_unreal_saved(dir_path):
                            size = self.get_directory_size(dir_path)
                            results.append(ScanResult(dir_path, ItemType.SAVED, size))
                        dirs.remove(dir_name)
                    
                    # Build
                    elif dir_name == "Build":
                        # Проверяем, что это действительно UE Build
                        if self.is_unreal_build(dir_path):
                            size = self.get_directory_size(dir_path)
                            results.append(ScanResult(dir_path, ItemType.BUILD, size))
                        dirs.remove(dir_name)
                    
                    # .vs
                    elif dir_name == ".vs":
                        # Проверяем, что это действительно .vs для UE проекта
                        if self.is_unreal_visual_studio(dir_path):
                            size = self.get_directory_size(dir_path)
                            results.append(ScanResult(dir_path, ItemType.VISUAL_STUDIO, size))
                        dirs.remove(dir_name)
                
                # Проверка файлов решения
                for file_name in files:
                    file_path = root_path / file_name
                    if file_name.endswith(('.sln', '.vcxproj', '.filters')):
                        # Проверяем, что файлы решения принадлежат UE проекту
                        if self.is_unreal_project_context(file_path):
                            size = file_path.stat().st_size
                            results.append(ScanResult(file_path, ItemType.SOLUTION_FILES, size))
            
            # Обновление UI в главном потоке
            self.root.after(0, self.scan_complete, results)
        
        except Exception as e:
            self.root.after(0, lambda: self.scan_error(str(e)))
    
    def is_unreal_project_context(self, path: Path) -> bool:
        """
        Проверяет, находится ли путь в контексте UE проекта
        (есть ли .uproject файл в родительских директориях, но не выше выбранной директории)
        """
        try:
            current = path.parent if path.is_file() else path
            selected_dir = self.selected_directory
            
            # Проверяем текущую директорию и родительские (до выбранной директории)
            while current and current.exists():
                # Не проверяем выше выбранной директории
                try:
                    current.relative_to(selected_dir)
                except ValueError:
                    # Вышли за пределы выбранной директории
                    break
                
                try:
                    # Ищем .uproject файлы в текущей директории
                    for item in current.iterdir():
                        if item.is_file() and item.suffix == '.uproject':
                            return True
                except (OSError, PermissionError):
                    pass
                
                if current == current.parent:  # Дошли до корня
                    break
                current = current.parent
        except Exception:
            pass
        return False
    
    def is_unreal_binaries(self, path: Path) -> bool:
        """Проверяет, является ли каталог Binaries каталогом UE проекта"""
        if not path.exists() or not path.is_dir():
            return False
        
        # Проверяем контекст проекта
        if not self.is_unreal_project_context(path):
            return False
        
        # Проверяем наличие характерных файлов (.dll, .exe, .pdb)
        try:
            for item in path.rglob('*'):
                if item.is_file():
                    ext = item.suffix.lower()
                    if ext in ('.dll', '.exe', '.pdb', '.dylib', '.so'):
                        return True
                    # Ограничиваем глубину поиска
                    if len(item.relative_to(path).parts) > 3:
                        break
        except Exception:
            pass
        return False
    
    def is_unreal_derived_data_cache(self, path: Path) -> bool:
        """Проверяет, является ли каталог DerivedDataCache каталогом UE"""
        if not path.exists() or not path.is_dir():
            return False
        
        # DerivedDataCache может находиться как в проекте, так и в общем хранилище UE
        # Проверяем структуру (хешированные папки, файлы .uasset, .umap)
        try:
            count = 0
            file_count = 0
            for item in path.iterdir():
                if item.is_dir():
                    # Хешированные папки (обычно длинные строки из букв и цифр)
                    if len(item.name) > 10 and all(c.isalnum() for c in item.name[:10]):
                        count += 1
                elif item.is_file():
                    ext = item.suffix.lower()
                    if ext in ('.uasset', '.umap', '.ubulk', '.uexp'):
                        file_count += 1
                # Если есть несколько хешированных папок или UE файлы - это скорее всего UE
                if count > 2 or file_count > 0:
                    return True
        except Exception:
            pass
        return False
    
    def is_unreal_intermediate(self, path: Path) -> bool:
        """Проверяет, является ли каталог Intermediate каталогом UE проекта"""
        if not path.exists() or not path.is_dir():
            return False
        
        # Проверяем контекст проекта
        if not self.is_unreal_project_context(path):
            return False
        
        # Intermediate должен содержать Build.cs файлы или .uprojectdirs
        try:
            for item in path.rglob('*'):
                if item.is_file():
                    if item.name.endswith('.Build.cs') or item.name == '.uprojectdirs':
                        return True
                    # Ограничиваем поиск
                    if len(item.relative_to(path).parts) > 4:
                        break
        except Exception:
            pass
        return False
    
    def is_unreal_saved(self, path: Path) -> bool:
        """Проверяет, является ли каталог Saved каталогом UE проекта"""
        if not path.exists() or not path.is_dir():
            return False
        
        # Проверяем контекст проекта
        if not self.is_unreal_project_context(path):
            return False
        
        # Saved должен содержать типичные папки: Config, Logs, SaveGames, и т.д.
        typical_dirs = {'Config', 'Logs', 'SaveGames', 'Crashes', 'Cooked', 'StagedBuilds'}
        try:
            for item in path.iterdir():
                if item.is_dir() and item.name in typical_dirs:
                    return True
        except Exception:
            pass
        return False
    
    def is_unreal_build(self, path: Path) -> bool:
        """Проверяет, является ли каталог Build каталогом UE проекта"""
        if not path.exists() or not path.is_dir():
            return False
        
        # Проверяем контекст проекта
        if not self.is_unreal_project_context(path):
            return False
        
        # Build должен содержать .sln или .vcxproj файлы
        try:
            for item in path.rglob('*.vcxproj'):
                if item.is_file():
                    return True
            # Также проверяем наличие .sln
            for item in path.glob('*.sln'):
                if item.is_file():
                    return True
        except Exception:
            pass
        return False
    
    def is_unreal_visual_studio(self, path: Path) -> bool:
        """Проверяет, является ли .vs каталогом UE проекта"""
        if not path.exists() or not path.is_dir():
            return False
        
        # .vs должен находиться рядом с .uproject или .sln
        parent = path.parent
        try:
            for item in parent.iterdir():
                if item.is_file():
                    if item.suffix in ('.uproject', '.sln'):
                        return True
        except Exception:
            pass
        return False
    
    def has_plugin_source(self, binaries_path: Path) -> bool:
        """
        Проверяет, есть ли исходники плагина (если это плагин).
        Если Binaries находится внутри Plugins/PluginName/Binaries, 
        проверяем наличие Plugins/PluginName/Source/
        """
        try:
            path_parts = binaries_path.parts
            
            # Ищем "Plugins" в пути
            if "Plugins" not in path_parts:
                return False
            
            # Находим индекс "Plugins" в пути
            plugins_idx = path_parts.index("Plugins")
            
            # Если после Plugins есть хотя бы одно имя (название плагина)
            if plugins_idx + 1 < len(path_parts):
                # Путь к корню плагина: .../Plugins/PluginName/
                plugin_root_parts = path_parts[:plugins_idx + 2]
                plugin_root = Path(*plugin_root_parts)
                
                # Проверяем наличие Source/
                source_dir = plugin_root / "Source"
                return source_dir.exists() and source_dir.is_dir()
        except (ValueError, IndexError, OSError):
            pass
        return False
    
    def get_directory_size(self, path: Path) -> int:
        """Получение размера директории с использованием os.scandir для эффективности"""
        total_size = 0
        try:
            with os.scandir(path) as entries:
                for entry in entries:
                    try:
                        if entry.is_file(follow_symlinks=False):
                            total_size += entry.stat(follow_symlinks=False).st_size
                        elif entry.is_dir(follow_symlinks=False):
                            total_size += self.get_directory_size(Path(entry.path))
                    except (OSError, PermissionError):
                        # Пропускаем файлы, к которым нет доступа
                        continue
        except (OSError, PermissionError):
            pass
        return total_size
    
    def scan_complete(self, results: List[ScanResult]):
        """Завершение сканирования"""
        self.scan_results = results
        self.is_scanning = False
        self.scan_progress_bar.stop()
        self.scan_progress_var.set(f"Найдено элементов: {len(results)}")
        self.scan_button.config(state=tk.NORMAL)
        
        if results:
            self.update_tree_display()
            self.delete_button.config(state=tk.NORMAL)
        else:
            messagebox.showinfo("Информация", "Временные файлы не найдены")
    
    def scan_error(self, error_msg: str):
        """Обработка ошибки сканирования"""
        self.is_scanning = False
        self.scan_progress_bar.stop()
        self.scan_progress_var.set("Ошибка сканирования")
        self.scan_button.config(state=tk.NORMAL)
        messagebox.showerror("Ошибка", f"Ошибка при сканировании:\n{error_msg}")
    
    def update_tree_display(self):
        """Обновление отображения дерева результатов"""
        # Очистка дерева
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        # Группировка по типам
        type_data: Dict[str, List[ScanResult]] = {}
        total_size = 0
        
        for result in self.scan_results:
            if self.checkbox_vars[result.item_type].get():
                if result.item_type not in type_data:
                    type_data[result.item_type] = []
                type_data[result.item_type].append(result)
                total_size += result.size
        
        # Добавление в дерево
        for item_type, results in sorted(type_data.items()):
            type_size = sum(r.size for r in results)
            type_node = self.tree.insert(
                "",
                "end",
                text=f"{item_type} ({len(results)} элементов)",
                values=(humanize.naturalsize(type_size, binary=True),),
                tags=(item_type,)
            )
            
            # Добавление отдельных элементов (первые 10 для каждого типа)
            for result in results[:10]:
                self.tree.insert(
                    type_node,
                    "end",
                    text=str(result.path.relative_to(self.selected_directory)),
                    values=(humanize.naturalsize(result.size, binary=True),)
                )
            
            if len(results) > 10:
                self.tree.insert(
                    type_node,
                    "end",
                    text=f"... и еще {len(results) - 10} элементов",
                    values=("",)
                )
        
        # Обновление общего размера
        self.total_size_var.set(
            f"Общий размер: {humanize.naturalsize(total_size, binary=True)}"
        )
    
    def start_deletion(self):
        """Запуск удаления"""
        if not self.scan_results:
            return
        
        # Подсчет выбранных элементов
        selected_results = [
            r for r in self.scan_results
            if self.checkbox_vars[r.item_type].get()
        ]
        
        if not selected_results:
            messagebox.showwarning("Предупреждение", "Не выбрано ни одного элемента для удаления")
            return
        
        total_size = sum(r.size for r in selected_results)
        total_size_str = humanize.naturalsize(total_size, binary=True)
        
        # Подтверждение
        confirm = messagebox.askyesno(
            "Подтверждение",
            f"Вы уверены, что хотите удалить {len(selected_results)} элементов?\n"
            f"Освободится место: {total_size_str}\n\n"
            f"Это действие нельзя отменить!"
        )
        
        if not confirm:
            return
        
        self.is_deleting = True
        self.delete_cancelled = False
        self.delete_button.config(state=tk.DISABLED)
        self.cancel_button.config(state=tk.NORMAL)
        self.delete_progress_bar['maximum'] = len(selected_results)
        self.delete_progress_bar['value'] = 0
        
        # Запуск удаления в отдельном потоке
        thread = threading.Thread(target=self.delete_items, args=(selected_results,), daemon=True)
        thread.start()
    
    def delete_items(self, items_to_delete: List[ScanResult]):
        """Удаление элементов"""
        deleted_count = 0
        deleted_files_count = 0
        freed_space = 0
        deleted_paths = []
        errors = []
        
        try:
            for i, result in enumerate(items_to_delete):
                if self.delete_cancelled:
                    break
                
                try:
                    # Обновление прогресса
                    progress_value = i + 1
                    progress_text = f"Удаление: {result.path.name}"
                    self.root.after(0, lambda v=progress_value: self.delete_progress_bar.config(value=v))
                    self.root.after(0, lambda t=progress_text: self.delete_progress_var.set(t))
                    
                    # Удаление
                    if result.path.exists():
                        if result.path.is_dir():
                            # Подсчитываем файлы перед удалением
                            files_in_dir = self.count_files_in_directory(result.path)
                            self.delete_directory(result.path)
                            deleted_files_count += files_in_dir
                        else:
                            result.path.unlink()
                            deleted_files_count += 1
                        
                        deleted_count += 1
                        freed_space += result.size
                        deleted_paths.append(str(result.path))
                    else:
                        # Файл уже не существует
                        errors.append(f"{result.path}: файл/папка не найдена")
                
                except PermissionError as e:
                    errors.append(f"{result.path}: недостаточно прав доступа")
                except Exception as e:
                    errors.append(f"{result.path}: {str(e)}")
        
        except Exception as e:
            errors.append(f"Общая ошибка: {str(e)}")
        
        # Завершение
        self.root.after(
            0,
            lambda: self.deletion_complete(
                deleted_count, deleted_files_count, freed_space, deleted_paths, errors
            )
        )
    
    def delete_directory(self, path: Path):
        """Рекурсивное удаление директории"""
        try:
            for item in path.iterdir():
                if item.is_dir():
                    self.delete_directory(item)
                else:
                    item.unlink()
            path.rmdir()
        except Exception as e:
            raise Exception(f"Не удалось удалить {path}: {str(e)}")
    
    def count_files_in_directory(self, path: Path) -> int:
        """Подсчет файлов в директории"""
        count = 0
        try:
            for item in path.rglob('*'):
                if item.is_file():
                    count += 1
        except Exception:
            pass
        return count
    
    def deletion_complete(
        self,
        deleted_count: int,
        deleted_files_count: int,
        freed_space: int,
        deleted_paths: List[str],
        errors: List[str]
    ):
        """Завершение удаления"""
        self.is_deleting = False
        self.delete_cancelled = False
        self.delete_button.config(state=tk.NORMAL)
        self.cancel_button.config(state=tk.DISABLED)
        self.delete_progress_var.set("Удаление завершено")
        
        # Создание отчета
        report_path = self.selected_directory / "cleanup_report.txt"
        self.create_report(report_path, deleted_count, deleted_files_count, freed_space, deleted_paths, errors)
        
        # Показать сводку
        message = (
            f"Удаление завершено!\n\n"
            f"Удалено элементов: {deleted_count}\n"
            f"Удалено файлов: {deleted_files_count}\n"
            f"Освобождено места: {humanize.naturalsize(freed_space, binary=True)}\n\n"
            f"Отчет сохранен в: {report_path}"
        )
        
        if errors:
            message += f"\n\nОшибки ({len(errors)}):\n" + "\n".join(errors[:5])
            if len(errors) > 5:
                message += f"\n... и еще {len(errors) - 5} ошибок"
        
        messagebox.showinfo("Завершено", message)
        
        # Обновление результатов
        self.start_scan()
    
    def create_report(
        self,
        report_path: Path,
        deleted_count: int,
        deleted_files_count: int,
        freed_space: int,
        deleted_paths: List[str],
        errors: List[str]
    ):
        """Создание текстового отчета"""
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("UnrealProjectCleaner - Отчет об очистке\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Директория: {self.selected_directory}\n\n")
            f.write(f"Удалено элементов: {deleted_count}\n")
            f.write(f"Удалено файлов: {deleted_files_count}\n")
            f.write(f"Освобождено места: {humanize.naturalsize(freed_space, binary=True)} ({freed_space} байт)\n\n")
            
            if deleted_paths:
                f.write("Удаленные пути:\n")
                f.write("-" * 80 + "\n")
                for path in deleted_paths:
                    f.write(f"{path}\n")
                f.write("\n")
            
            if errors:
                f.write(f"Ошибки ({len(errors)}):\n")
                f.write("-" * 80 + "\n")
                for error in errors:
                    f.write(f"{error}\n")
                f.write("\n")
            
            f.write("=" * 80 + "\n")
    
    def cancel_operation(self):
        """Отмена операции"""
        if self.is_deleting:
            confirm = messagebox.askyesno(
                "Отмена",
                "Вы уверены, что хотите отменить удаление?"
            )
            if confirm:
                self.delete_cancelled = True
                self.cancel_button.config(state=tk.DISABLED)


def main():
    """Точка входа"""
    root = tk.Tk()
    app = UnrealProjectCleaner(root)
    root.mainloop()


if __name__ == "__main__":
    main()
