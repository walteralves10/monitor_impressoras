# teste_direto.py
# Execute este teste específico
IP_SUA_IMPRESSORA = "192.168.15.77"  # SEU IP AQUI
OID_CONTADOR = ".1.3.6.1.4.1.2435.2.3.9.4.3.1.3.0"

from snmp_brother_fixed import debug_oid
debug_oid(IP_SUA_IMPRESSORA, OID_CONTADOR)