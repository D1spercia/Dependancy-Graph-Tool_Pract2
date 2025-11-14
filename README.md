# Dependency Graph Tool

Инструмент для построения графа зависимостей npm-пакетов (или тестовых пакетов) и генерации изображения графа.

## Что делает программа

* Читает параметры из CSV-файла.
* Собирает зависимости пакета (через npm API или из тестового файла).
* Строит граф зависимостей с нужной глубиной.
* Создаёт Mermaid-файл (`.mmd`).
* Генерирует PNG-картинку графа (через `mmdc`).

---

## Формат config.csv

Файл должен содержать строки вида:

```
package_name,express
repo_url,https://registry.npmjs.org/
test_mode,false
output_file,output.json
max_depth,3
target_package,express
```

**test_mode=true** — значит `repo_url` указывает на текстовый файл вида:

```
A:B,C
B:C
C:
```

---

## Установка

### 1. Python 3

Установить Python, если ещё нет.

### 2. Mermaid CLI (для PNG)

```bash
npm install -g @mermaid-js/mermaid-cli
```

Если PowerShell блокирует:

```bash
Set-ExecutionPolicy RemoteSigned -Scope CurrentUser
```

---

## Запуск

```bash
python dependency_graph_tool.py config.csv
```

---

## Результат

После запуска появятся файлы:

* `имяПакета_graph.mmd` — Mermaid диаграмма
* `имяПакета_graph.png` — картинка графа
* `output.json` — JSON-структура зависимостей

---

Если хочешь — сделаю ещё более короткий вариант или версию на английском.
