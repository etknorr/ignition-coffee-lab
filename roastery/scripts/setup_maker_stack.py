#!/usr/bin/env python3
"""Set up the live data stack on the 2027 beta gateway: CoreHistorian,
the `db` database connection and `db` SQL historian provider the
Roastery app runs on, the RoasterSim device (the roastery v4 script
uploads its program and builds the RoastBatch UDT + instance on top),
NorthPlantSim device + program, and NorthPlant tags.
Uses api27.py (2027 token). Idempotent-ish. Run with wsvenv python.

HUNT-351 (polish round 51): the RoasterSim device, the `db`
connection and the `db` historian used to be created by nothing
in this repo (they reached the lab gateway through the Docker
config resources), so the script provisioning path exited at the
v4 script's first step on a bare gateway. They are created here
now. The connection password is never committed: it comes from
the DB_PASSWORD environment variable (the same variable the
Docker compose file reads), falling back to the lab's local
.roastery-pgpass file when that exists.
"""
import json, os, sys
from api27m import api

NP_CSV = """TimeInterval,BrowsePath,ValueSource,DataType
0,BoilerSupplyTemp,"sine(170,190,47,true)",Double
0,BoilerReturnTemp,"sine(165,180,59,true)",Double
0,FillerRate,"random(1150,1280,true)",Double
0,SteamHeaderPressure,"sine(95,102,53,true)",Double
0,Line1OEE,"sine(82,93,71,true)",Double
0,AirHandlerTemp,"sine(58,66,43,true)",Double
0,ChillerLoopTemp,"sine(42,48,67,true)",Double
0,PackerInfeedRate,"ramp(0,1200,90,true)",Double
"""

def create_device(name):
    st, out = api('GET', f'/resources/find/com.inductiveautomation.opcua/device/{name}')
    if st == 200:
        print(f'device {name} already exists')
        return out.get('signature')
    body = {'name': name, 'config': {
        'profile': {'type': 'ProgrammableSimulatorDevice'},
        'settings': {'repeat': True, 'timeIntervalRate': 1000,
                     'legacyMode': False}}}
    st, out = api('POST', '/resources/com.inductiveautomation.opcua/device',
                  body=json.dumps([body]))
    print(f'device {name} create HTTP', st)
    if st not in (200, 201):
        print(json.dumps(out)[:600]); sys.exit(1)
    st, out = api('GET', f'/resources/find/com.inductiveautomation.opcua/device/{name}')
    return out.get('signature') if isinstance(out, dict) else None

def upload_csv(name, csv, sig):
    st, out = api('PUT',
                  f'/resources/datafile/com.inductiveautomation.opcua/device/{name}/instructions.csv',
                  body=csv, params={'signature': sig} if sig else None,
                  ctype='application/octet-stream')
    print(f'{name} csv upload HTTP', st, str(out)[:160])

def _db_password():
    pw = os.environ.get('DB_PASSWORD')
    if pw:
        return pw
    for cand in (os.path.expanduser(
            '~/workspace/ignition-lab/.roastery-pgpass'),):
        try:
            with open(cand) as f:
                pw = f.read().strip()
            if pw:
                return pw
        except Exception:
            pass
    return None


def _encrypt(plaintext):
    """Encrypt a secret through the gateway's own encryption
    endpoint: an Embedded secret's data is a JWE object, and
    posting the plaintext in its place creates a connection
    whose datasource faults on an undecryptable secret
    (learned live in the HUNT-351 proof)."""
    st, out = api('POST', '/encryption/encrypt', body=plaintext,
                  ctype='text/plain')
    if st != 200 or not isinstance(out, dict):
        print('secret encryption failed', st, str(out)[:300])
        sys.exit(1)
    return out


def create_db_connection():
    """The `db` Postgres connection every Roastery named query
    runs on (HUNT-351). Mirrors the live resource exactly."""
    st, out = api('GET', '/resources/find/ignition/database-connection/db')
    if st == 200:
        print('database connection db already exists')
        return
    pw = _db_password()
    if not pw:
        print('database connection db is missing and no password '
              'is available: set DB_PASSWORD (see README) and '
              'rerun. Nothing else was provisioned for the '
              'Roastery stack.')
        sys.exit(1)
    config = {
        'connectURL': 'jdbc:postgresql://localhost:5432/db',
        'connectionProps': '', 'connectionResetParams': '',
        'defaultTransactionLevel': 'DEFAULT',
        'driver': 'PostgreSQL', 'evictionRate': -1,
        'evictionTests': 3, 'evictionTime': 1800000,
        'failoverMode': 'STANDARD',
        'includeSchemaInTableName': False,
        # The config API reads the password as a secret
        # object whose data is the gateway-encrypted JWE
        # (see _encrypt); a bare string fails its 'type'
        # check and the plaintext faults decryption.
        'password': {'type': 'Embedded', 'data': _encrypt(pw)},
        'poolInitSize': 0, 'poolMaxActive': 8, 'poolMaxIdle': 8,
        'poolMaxWait': 5000, 'poolMinIdle': 0,
        'slowQueryLogThreshold': 60000, 'testOnBorrow': True,
        'testOnReturn': False, 'testWhileIdle': False,
        'translator': 'POSTGRES', 'username': 'ignition',
        'validationQuery': 'SELECT 1', 'validationSleepTime': 10000}
    body = {'name': 'db', 'config': config}
    st, out = api('POST', '/resources/ignition/database-connection',
                  body=json.dumps([body]))
    print('database connection db create HTTP', st)
    if st not in (200, 201):
        print(json.dumps(out)[:600]); sys.exit(1)


def create_sql_historian():
    """The `db` SQL historian provider the app's history enabled
    tags record to (HUNT-351). Mirrors the live resource."""
    st, out = api('GET', '/resources/find/com.inductiveautomation.historian/historian-provider/db')
    if st == 200:
        print('historian db already exists')
        return
    body = {'name': 'db', 'config': {
        'profile': {'type': 'SqlHistorian'},
        'settings': {'database': 'db',
                     'partition': {'enabled': True,
                                   'optimized': False,
                                   'optimizedWindowSeconds': 60,
                                   'partitionSeedQueryLimit': 2,
                                   'size': 1, 'sizeUnits': 'MONTH'},
                     'pruning': {'age': 1, 'ageUnits': 'YEAR',
                                 'enabled': False},
                     'staleMultiplier': 2, 'trackSce': True}}}
    st, out = api('POST', '/resources/com.inductiveautomation.historian/historian-provider',
                  body=json.dumps([body]))
    print('historian db create HTTP', st)
    if st not in (200, 201):
        print(json.dumps(out)[:600]); sys.exit(1)


def opc(name, item, device, history=False):
    t = {'name': name, 'tagType': 'AtomicTag', 'valueSource': 'opc',
         'dataType': 'Float8', 'opcServer': 'Ignition OPC UA Server',
         'opcItemPath': f'[{device}]{item}'}
    if history:
        t.update({'historyEnabled': True, 'historyProvider': 'CoreHistorian',
                  'historySampleMode': 'Periodic', 'historySampleRate': 2,
                  'historySampleRateUnits': 'SEC'})
    return t

def main():
    # ---- historian first so tags can reference it
    st, out = api('GET', '/resources/find/com.inductiveautomation.historian/historian-provider/CoreHistorian')
    if st == 200:
        print('historian CoreHistorian already exists')
    else:
        body = {'name': 'CoreHistorian', 'config': {
            'profile': {'type': 'CoreHistorian'},
            'settings': {'partitionInterval': 'WEEK',
                         'dataDeduplication': False,
                         'maintenanceSettings': {
                             'strategy': 'NONE', 'directory': '',
                             'maintenanceAgeUnits': 'MONTH',
                             'maintenanceAge': 6}}}}
        st, out = api('POST', '/resources/com.inductiveautomation.historian/historian-provider',
                      body=json.dumps([body]))
        print('historian create HTTP', st)
        if st not in (200, 201):
            print(json.dumps(out)[:600]); sys.exit(1)

    # ---- the Roastery stack's data plumbing (HUNT-351):
    # the db connection, the db historian on it, and the
    # RoasterSim device the v4 script programs.
    create_db_connection()
    create_sql_historian()
    create_device('RoasterSim')

    # ---- NorthPlantSim device + program
    sig = create_device('NorthPlantSim')
    print('NorthPlantSim signature:', sig)
    upload_csv('NorthPlantSim', NP_CSV, sig)

    # ---- NorthPlant tags
    st, out = api('GET', '/tags/export',
                  params={'provider': 'default', 'type': 'json',
                          'path': 'NorthPlant', 'recursive': 'true'})
    if st == 200 and 'BoilerSupplyTemp' in json.dumps(out):
        print('NorthPlant tags already exist, skipping import')
    else:
        folder = {'name': 'NorthPlant', 'tagType': 'Folder', 'tags': [
            opc('BoilerSupplyTemp', 'BoilerSupplyTemp', 'NorthPlantSim', history=True),
            opc('BoilerReturnTemp', 'BoilerReturnTemp', 'NorthPlantSim', history=True),
            opc('FillerRate', 'FillerRate', 'NorthPlantSim'),
            opc('SteamHeaderPressure', 'SteamHeaderPressure', 'NorthPlantSim'),
            opc('Line1OEE', 'Line1OEE', 'NorthPlantSim'),
            opc('AirHandlerTemp', 'AirHandlerTemp', 'NorthPlantSim'),
            opc('ChillerLoopTemp', 'ChillerLoopTemp', 'NorthPlantSim'),
            opc('PackerInfeedRate', 'PackerInfeedRate', 'NorthPlantSim'),
        ]}
        st, out = api('POST', '/tags/import', body=json.dumps(folder),
                      params={'provider': 'default', 'type': 'json',
                              'collisionPolicy': 'Abort'},
                      ctype='application/octet-stream')
        print('NorthPlant import HTTP', st, json.dumps(out)[:300])

if __name__ == '__main__':
    main()
