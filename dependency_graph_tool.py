import csv
import sys
import os
import urllib.request
import urllib.error
import json
import subprocess
from typing import Dict, Any, Optional

# 1. Список ожидаемых параметров
REQUIRED_PARAMS = { # Словарь, определяет ожидаемые параметры из конфига, а также их тип
    'package_name': str,
    'repo_url': str,
    'test_mode': lambda x: x.lower() in ('true', '1', 't', 'y', 'yes'),
    'output_file': str,
    'max_depth': int,
    'target_package': str
}

def load_config(config_path):
    # Загружает и валидирует параметры из csv-файла
    # config_path: путь к csv-файлу
    # возвращает словарь с параметрами

    if not os.path.exists(config_path):
        print(f"Ошибка: Конфигурационный файл не найден по пути: {config_path}", file=sys.stderr)
        sys.exit(1)
    
    config = {}

    try:
        with open(config_path, mode='r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)

            for row_index, row in enumerate(reader):
                if not row:
                    continue # Пропуск пустых строк

                if len(row) < 2: # проверка формата: строка должна содержать как минимум ключ и значение
                    print(f"Ошибка: некорректный формат в строке {row_index+1} файла. Ожидалось 'ключ,значение'. Пропущена строка: {row}", file=sys.stderr)
                    continue

                key = row[0].strip()
                value_str = row[1].strip()

                if key in REQUIRED_PARAMS: # Проверяем, что ключ является ожидаемым параметром
                    try:
                        config[key] = REQUIRED_PARAMS[key](value_str) # приведение значения к требуемому типу
                    except ValueError:
                        print(f"Ошибка: некорректное значение '{value_str}' для параметра '{key}'. Ожидается тип {REQUIRED_PARAMS[key].__name__}", file=sys.stderr)
                        sys.exit(1)

    except csv.Error as e:
        print(f"Ошибка парсинга CSV-файла: {config_path} в строке {reader.line_num}: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Произошла непредвиденная ошибка при чтении файла: {e}", file=sys.stderr)
        sys.exit(1)

    missing_params = REQUIRED_PARAMS.keys() - config.keys()
    if missing_params:
        print(f"Ошибка: В конфигурационном файле отсутствуют обязательные параметры: {', '.join(missing_params)}", file=sys.stderr)
        sys.exit(1)
        
    if config.get('max_depth') is not None and config['max_depth'] < 0:
        print(f"Ошибка: Параметр 'max_depth' должен быть неотрицательным числом, получено: {config['max_depth']}", file=sys.stderr)
        sys.exit(1)

    return config


def load_test_repo(file_path: str) -> Dict[str, list]:
    if not os.path.exists(file_path):
        print(f"Ошибка: тестовый файл '{file_path}' не найден.", file=sys.stderr)
        sys.exit(1)
    
    graph = {}
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if ':' not in line:
                print(f"Ошибка в строке: {line}. Ожидался формат 'A:B,C,D'", file=sys.stderr)
                continue
            pkg, deps = line.split(':', 1)
            graph[pkg.strip()] = [d.strip() for d in deps.split(',') if d.strip()]
        return graph
    

def build_dependency_graph_bfs(package_name: str, get_deps_func, max_depth: int):
    visited = set()
    graph = {}

    def bfs_recursive(queue, depth):
        if not queue or depth > max_depth:
            return
        next_queue = []
        for pkg in queue:
            if pkg in visited:
                continue
            visited.add(pkg)
            deps = get_deps_func(pkg)
            graph[pkg] = deps or []
            for dep in graph[pkg]:
                if dep not in visited:
                    next_queue.append(dep)
        bfs_recursive(next_queue, depth+1)

    bfs_recursive([package_name], 1)
    return graph

def build_reverse_graph(graph: dict) -> dict:
    reverse_graph = {pkg: [] for pkg in graph}
    for pkg, deps in graph.items():
        for dep in deps:
            if dep not in reverse_graph:
                reverse_graph[dep] = []
            reverse_graph[dep].append(pkg)
    return reverse_graph

def get_reverse_dependencies(reverse_graph: dict, target_pkg: str, max_depth: int):
    visited = set()
    result = set()

    def bfs_recursive(queue, depth):
        if not queue or depth > max_depth:
            return
        next_queue = []
        for pkg in queue:
            if pkg in visited:
                continue
            visited.add(pkg)
            for dep in reverse_graph.get(pkg, []):
                if dep not in visited:
                    result.add(dep)
                    next_queue.append(dep)
        bfs_recursive(next_queue, depth + 1)

    bfs_recursive([target_pkg], 1)
    return result


def get_dependencies_func_builder(test_mode: bool, repo_url: str, test_file_path: Optional[str] = None):
    if test_mode:
        test_repo = load_test_repo(test_file_path)
        return lambda pkg: test_repo.get(pkg, [])
    else:
        return lambda pkg: list((fetch_direct_dependencies(pkg, repo_url) or {}).keys())

def fetch_direct_dependencies(package_name: str, repo_url: str) -> Optional[Dict[str, str]]:
    # Извлекает прямые зависимости npm-проекта
    # Возвращает словарь зависимостей {имя: версия} или None

    # Формирование url для получения метаданных пакета
    if not repo_url.endswith('/'):
        repo_url += '/'

    package_url = f"{repo_url}{package_name}"

    print(f"Попытка извлечь данные по URL: {package_url}")

    try:
        # HTTP запрос к репозиторию
        with urllib.request.urlopen(package_url) as response:
            if response.status != 200:
                print(f"Ошибка HTTP: не удалось получить данные для пакета '{package_name}'. Статус: {response.status}", file=sys.stderr)
                return None
            
            data = response.read().decode('utf-8')
            metadata = json.loads(data)

    except urllib.error.URLError as e:
        print(f"Ошибка сети/URL при запросе пакета '{package_name}': {e.reason}", file=sys.stderr)
        return None
    except json.JSONDecodeError:
        print(f"Ошибка: Некорректный JSON-ответ.", file=sys.stderr)
        return None
    except Exception as e:
        print(f"Произошла непредвиденная ошибка при запросе данных: {e}", file=sys.stderr)
        return None
    

    # Извлечение информации о зависимостях из полного JSON-ответа

    # находим, какая версия помечена latest
    latest_version_tag = metadata.get('dist-tags', {}).get('latest')
    if not latest_version_tag:
        print(f"Ошибка: не удалось найти тег 'latest' для пакета {package_name}.", file=sys.stderr)
        return None
    
    # извлекаем метаданные для latest версии
    version_metadata = metadata.get('versions', {}).get(latest_version_tag)
    if not version_metadata:
        print(f"Ошибка: не удалось найти метаданные для версии {latest_version_tag}", file=sys.stderr)
        return None
    
    # извлекаем прямые зависимости (ключ 'dependencies')
    dependencies = version_metadata.get('dependencies', {})
    
    return dependencies


def generate_mermaid(graph: dict) -> str:
    lines = ["graph TD"]
    for pkg, deps in graph.items():
        if not deps:
            lines.append(f"    {pkg}")
        else:
            for dep in deps:
                lines.append(f"    {pkg} --> {dep}")
    return "\n".join(lines)


def save_mermaid_to_file(mermaid_text: str, filename: str):
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(mermaid_text)

def render_mermaid_to_png(mermaid_file: str, output_png: str):
    try:
        subprocess.run([r"C:\Users\bro\AppData\Roaming\npm\mmdc.cmd", "-i", mermaid_file, "-o", output_png], check=True)
        print(f"PNG изображение сохранено: {output_png}")
    except FileNotFoundError:
        print("Ошибка: утилита mermaid-cli (mmdc) не установлена. Установить через:")
        print("npm install -g @mermaid-js/mermaid-cli")
    except subprocess.CalledProcessError as e:
        print(f"Ошибка при генерации PNG: {e}")

def main():
    if len(sys.argv) != 2:
        print("Использование: python dependency_graph_tool.py <путь_к_config.csv>", file=sys.stderr)
        sys.exit(1)

    config_file_path = sys.argv[1]
    config = load_config(config_file_path)

    package_name = config['package_name']
    repo_url = config['repo_url']
    test_mode = config['test_mode']
    output_file = config['output_file']
    max_depth = config['max_depth']
    target_package = config['target_package']

    print(f"---Построение графа зависимостей зависимостей для {package_name}---")
    test_file_path = repo_url if test_mode else None
    get_deps_func = (lambda pkg: load_test_repo(repo_url).get(pkg, [])) if test_mode else None

    graph = build_dependency_graph_bfs(package_name, get_deps_func, max_depth)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(graph, f, ensure_ascii=False, indent=4)

    print("\n---Граф зависимостей---")
    mermaid_text = generate_mermaid(graph)
    mermaid_file = f"{package_name}_graph.mmd"
    png_file = f"{package_name}_graph.png"

    save_mermaid_to_file(mermaid_text, mermaid_file)
    render_mermaid_to_png(mermaid_file, png_file)


if __name__ == "__main__":
    main()