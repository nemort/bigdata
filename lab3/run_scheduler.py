import luigi.cmdline

if __name__ == "__main__":
    # Запускаем сервер на порту 8082
    print("Запускаю сервер Luigi на http://localhost:8082 ...")
    luigi.cmdline.luigid(['--port', '8082'])
