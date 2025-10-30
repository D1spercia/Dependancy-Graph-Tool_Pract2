import csv
import sys
import os
import urllib.request
import urllib.error
import json
from typing import Dict, Any, Optional

# 1. Список ожидаемых параметров
REQUIRED_PARAMS = {
    'package_name': str,
    'repo_url': str,
    'test_mode': lambda x: x.lower() in ('true', '1', 't', 'y', 'yes'),
    'output_file': str,
    'max_depth': int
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
                    continue

                if len(row) < 2:
                    print(f"Ошибка: некорректный формат в строке {row_index+1} файла. Ожидалось 'ключ,значение'. Пропущена строка: {row}", file=sys.stderr)
                    continue

                key = row[0].strip()
                value_str = row[1].strip()

                if key in REQUIRED_PARAMS:
                    try:
                        config[key] = REQUIRED_PARAMS[key](value_str)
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


def fetch_direct_dependencies(package_name: str, repo_url: str) -> Optional[Dict[str, str]]:
    # Извлекает прямые зависимости npm-проекта

    # Формирование url для получения метаданных пакета
    if not repo_url.endswith('/'):
        repo_url += '/'

    package_url = f"{repo_url}{package_name}"

    print(f"Попытка извлечь данные по URL: {package_url}")

    try:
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
    

    latest_version_tag = metadata.get('dist-tags', {}).get('latest')
    if not latest_version_tag:
        print(f"Ошибка: не удалось найти тег 'latest' для пакета {package_name}.", file=sys.stderr)
        return None
    
    version_metadata = metadata.get('versions', {}).get(latest_version_tag)
    if not version_metadata:
        print(f"Ошибка: не удалось найти метаданные для версии {latest_version_tag}", file=sys.stderr)
        return None
    
    dependencies = version_metadata.get('dependencies', {})
    
    return dependencies


def main():
    
    if len(sys.argv) != 2:
        print("Использование: python dependency_graph_tool.py <путь_к_config.csv>", file=sys.stderr)
        sys.exit(1)

    config_file_path = sys.argv[1]

    print(f"Запуск чтения конфигурации из: {config_file_path}\n")

    config_params = load_config(config_file_path)

    package_name = config_params['package_name']
    repo_url = config_params['repo_url']

    print("---Сбор зависимостей для пакета---")

    direct_dependencies = fetch_direct_dependencies(package_name, repo_url)

    #Вывод прямых зависемостей
    if direct_dependencies is not None:
        if direct_dependencies:
            print(f"\nПрямые зависимости пакета '{package_name}':")
            for dep, version in direct_dependencies.items():
                print(f" - {dep}: {version}")
        else:
            print(f"\nПакет '{package_name}' не имеет прямых зависимостей")
    else:
        print("\nСбор данных завершился ошибкой")

if __name__ == "__main__":
    main()