"""Reviewable, single-use Google Calendar event creation with popup reminders."""
from datetime import datetime,timedelta,timezone
import hashlib
import json
import time
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
import requests
from fastapi import HTTPException
from pydantic import BaseModel,Field,AwareDatetime,ConfigDict,model_validator
from app.db import session
from app.services import google_oauth as google


class CalendarEventIn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    title: str=Field(min_length=1,max_length=200)
    description: str=Field(default='',max_length=3000)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    time_zone: str=Field(min_length=1,max_length=100)
    reminder_minutes: int=Field(default=10,ge=0,le=40320)

    @model_validator(mode='after')
    def validate_event(self):
        self.title=self.title.strip()
        if not self.title: raise ValueError('Enter an event title.')
        try: zone=ZoneInfo(self.time_zone)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Use a valid IANA time zone, such as Asia/Kolkata.') from None
        start=self.starts_at.astimezone(timezone.utc)
        end=self.ends_at.astimezone(timezone.utc)
        if start<=datetime.now(timezone.utc): raise ValueError('Choose a future start time.')
        if end<=start or end-start>timedelta(days=7): raise ValueError('End must follow start, with a duration of at most seven days.')
        if start-timedelta(minutes=self.reminder_minutes)<=datetime.now(timezone.utc):
            raise ValueError('Choose a reminder time that is still in the future.')
        for value in (self.starts_at,self.ends_at):
            if value.utcoffset()!=value.astimezone(zone).utcoffset():
                raise ValueError('The UTC offset must match the selected time zone on that date.')
        return self


def prepare_event(uid,event:CalendarEventIn):
    if not google.status(uid)['calendar_write_connected']:
        raise HTTPException(409,'Connect Calendar reminders before preparing an event. Your read-only connection remains available.')
    snapshot={'event':event.model_dump(mode='json'),'prepared_at':int(time.time())}
    with session() as db:
        ident=db.execute('INSERT INTO approvals(user_id,action,payload) VALUES(?,?,?) RETURNING id',
                         (uid,'google_create_event',json.dumps(snapshot))).fetchone()['id']
        snapshot['event_id']=hashlib.sha256(f'scorpions-event:{uid}:{ident}'.encode()).hexdigest()
        db.execute('UPDATE approvals SET payload=? WHERE id=? AND user_id=?',(json.dumps(snapshot),ident,uid))
    return {'approval_id':ident,'calendar':'primary','reminder_method':'popup',**snapshot['event']}


def create_event(uid,approval_id):
    with session() as db:
        row=db.execute("SELECT payload FROM approvals WHERE id=? AND user_id=? AND action='google_create_event' AND status='pending'",(approval_id,uid)).fetchone()
    if not row: raise HTTPException(409,'Event approval was already used or is unavailable. Nothing was created again.')
    snapshot=json.loads(row['payload'])
    if snapshot['prepared_at']<time.time()-900:
        with session() as db:
            db.execute("UPDATE approvals SET status='expired' WHERE id=? AND user_id=? AND status='pending'",(approval_id,uid))
        raise HTTPException(409,'This event review expired. Prepare a fresh review before creating it.')
    try: event=CalendarEventIn(**snapshot['event'])
    except ValueError: raise HTTPException(409,'Event or reminder time has passed. Prepare a fresh review.') from None
    token=google.access_token(uid,'calendar_write')
    with session() as db:
        claimed=db.execute("UPDATE approvals SET status='executing' WHERE id=? AND user_id=? AND action='google_create_event' AND status='pending' RETURNING payload",(approval_id,uid)).fetchone()
        if not claimed: raise HTTPException(409,'Event approval was already used or is unavailable. Nothing was created again.')
    payload={'id':snapshot['event_id'],'summary':event.title,'description':event.description,
             'start':{'dateTime':event.starts_at.isoformat(),'timeZone':event.time_zone},
             'end':{'dateTime':event.ends_at.isoformat(),'timeZone':event.time_zone},
             'visibility':'private','reminders':{'useDefault':False,'overrides':[{'method':'popup','minutes':event.reminder_minutes}]}}
    outcome='unknown'
    try:
        response=requests.post('https://www.googleapis.com/calendar/v3/calendars/primary/events',
            headers={'Authorization':'Bearer '+token},params={'sendUpdates':'none'},json=payload,
            timeout=(5,30),allow_redirects=False)
        if response.status_code in (200,201): outcome='completed'
        elif 400<=response.status_code<500 and response.status_code not in (408,409,429): outcome='failed'
    except requests.RequestException: pass
    with session() as db:
        db.execute('UPDATE approvals SET status=? WHERE id=? AND user_id=?',(outcome,approval_id,uid))
    if outcome!='completed':
        raise HTTPException(503,'Google did not confirm event creation. Check Google Calendar before preparing another event; this approval cannot be retried automatically.')
    return {'created':True,'event_id':snapshot['event_id'],'message':'Google Calendar accepted the event and popup reminder.'}
