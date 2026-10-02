Склонируйте репозиторий к себе на ПК, с помощью команды 
```cd /путь к файлу/```, перейдите в папку с файлам и task1.py, task2.py.
Создайте виртуальное окружение с помощью команды в терминале ```pythom -m venv venv```.

В зависимости от вашей ОС активируйте виртуальное окружние с помощью команды:

Для Windows: ```.venv\Scripts\activate.bat```

Для Linux: ```source .venv/bin/activate```.

После можете запускать файл с помощью команды ```python task1.py/task2.py```, для успешной работы Скрипта чтения и валидации JSON/CSV файлов необходимо разместить в папке где лежат task1.py, task2.py файлы необходимые для чтения и написать название файла в пути 

```if __name__ == "__main__":
    try:
        path = Path(__file__).parent.absolute()
        path_json = path/'practik.json' ##после "/" написать название файла.
        path_1 = Path(r"D:\Стажировка\praktika_1_ned\practick.csv")
        validator = ReadValidCLS(path_json)
        result = validator.read()```