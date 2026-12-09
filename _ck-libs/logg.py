'''
CRITICAL
ERROR
WARNING
INFO
DEBUG
NOTSET
'''

import logging, os, datetime

log_filename = datetime.now().strftime(f"{os.path.splitext(os.path.basename(__file__))[0]}_log_file_%Y%m%d%H%M%S.log")
log_filepath = os.path.join(os.path.dirname(__file__), log_filename)

logging.basicConfig(
    format="%(asctime)s %(levelname)-8s %(message)s",
    level=logging.DEBUG,
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[ #To write log to file
        logging.FileHandler(log_filepath),
        logging.StreamHandler(sys.stdout)
    ]
)

logging.info("Test info")
logging.error("Test error")
logging.warning("Test warning")
logging.critical("Test critical")
logging.debug("Test debug")
