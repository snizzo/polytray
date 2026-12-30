from config import AppConfig


class Log:
    
    @staticmethod
    def debug(string) -> None:
        if AppConfig.get_testing():
            print(string)