"""Convert explicit local event inputs; refuse ambiguous or nonexistent DST times."""
from datetime import datetime,timezone
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError


def local_event_times(start_date,start_time,end_date,end_time,time_zone):
    try: zone=ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError,ValueError): raise ValueError('Use an IANA time zone such as Asia/Kolkata or Europe/London.') from None
    result=[]
    for day,clock in ((start_date,start_time),(end_date,end_time)):
        local=datetime.combine(day,clock).replace(tzinfo=None)
        aware=local.replace(tzinfo=zone)
        if aware.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)!=local:
            raise ValueError('This local time does not exist because the clocks change. Choose another time.')
        if aware.utcoffset()!=local.replace(tzinfo=zone,fold=1).utcoffset():
            raise ValueError('This local time occurs twice because the clocks change. Choose an unambiguous time.')
        result.append(aware.isoformat())
    return tuple(result)
