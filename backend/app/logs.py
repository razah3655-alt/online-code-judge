import json
import logging

from app.config import get_settings


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Never pass test inputs, outputs or student code to a logger."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record), "level": record.levelname,
            "logger": record.name, "message": record.getMessage(),
        }
        if record.exc_info:
            # Only type and location. Exception texts can quote the data that caused them.
            trace = record.exc_info[2]
            while trace and trace.tb_next:
                trace = trace.tb_next
            where = f"{trace.tb_frame.f_code.co_filename}:{trace.tb_lineno}" if trace else ""
            entry["error"] = f"{record.exc_info[0].__name__} at {where}"
        return json.dumps(entry)


def setup_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=get_settings().log_level, handlers=[handler], force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)
