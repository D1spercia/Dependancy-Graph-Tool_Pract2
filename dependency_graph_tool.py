import csv
import sys
import os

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


def main():
    
    if len(sys.argv) != 2:
        print("Использование: python dependency_graph_tool.py <путь_к_config.csv>", file=sys.stderr)
        sys.exit(1)

    config_file_path = sys.argv[1]

    print(f"Запуск чтения конфигурации из: {config_file_path}\n")

    config_params = load_config(config_file_path)

    print("---Настраиваемые параметры---")
    for key, value in config_params.items():
        print(f"{key}: {value} (тип: {type(value).__name__})")
    print("-----------------------------")


if __name__ == "__main__":
    main()