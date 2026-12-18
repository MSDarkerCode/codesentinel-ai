def read_log(day):
    return open("/var/log/app-" + day + ".log").read()
