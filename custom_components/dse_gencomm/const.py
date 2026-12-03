"""Constants for the DSE GenComm integration."""

DOMAIN = "dse_gencomm"

CONF_CONNECTION = "connection"
CONF_SLAVE = "slave"
CONF_BAUDRATE = "baudrate"
CONF_BYTESIZE = "bytesize"
CONF_PARITY = "parity"
CONF_STOPBITS = "stopbits"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_ALLOW_CONTROL = "allow_control"
CONF_MANUAL_CREATE = "manual_create"
CONF_MANUAL_ENTITIES = "manual_entities"

CONNECTION_TCP = "tcp"
CONNECTION_SERIAL = "serial"

DEFAULT_PORT = 502
DEFAULT_SLAVE = 1
DEFAULT_BAUDRATE = 9600
DEFAULT_BYTESIZE = 8
DEFAULT_PARITY = "N"
DEFAULT_STOPBITS = 1
# Seconds to wait after one read cycle finishes before starting the next.
DEFAULT_SCAN_INTERVAL = 1.0
MIN_SCAN_INTERVAL = 0.05
MAX_SCAN_INTERVAL = 600
DEFAULT_TIMEOUT = 5

MANUFACTURER = "Deep Sea Electronics"
