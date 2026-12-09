import logging
import warnings
from datetime import datetime

# Generate a filename with date and time
log_filename = f"ingestion_api_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logger = logging.getLogger("Ingestion API")
logger.setLevel(logging.INFO)
logger.handlers = []
warnings.filterwarnings("ignore")

# Formatter
formatter = logging.Formatter('%(asctime)s %(levelname)-8s %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

# File handler
file_handler = logging.FileHandler(log_filename)
file_handler.setFormatter(formatter)

# Console handler
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)

# Add handlers
logger.addHandler(file_handler)
logger.addHandler(console_handler)