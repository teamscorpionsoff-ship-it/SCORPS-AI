"""Authenticated Google connection endpoints and safe OAuth browser callbacks."""
from html import escape
from fastapi import APIRouter,Depends,Request,HTTPException,Form
from fastapi.responses import HTMLResponse,RedirectResponse
from pydantic import BaseModel,Field
from app.auth import current_user
from app.config import get_settings
from app.services import google_oauth as google
from app.services.calendar_reminders import CalendarEventIn

router=APIRouter(prefix='/api/integrations/google')
HEADERS={'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
         'Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}
# Chromium applies form-action to the redirect after POST as well as its target.
# Only this landing form may redirect to Google's fixed OAuth authorization path.
LANDING_HEADERS={**HEADERS,'Content-Security-Policy':
    "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self' https://accounts.google.com/o/oauth2/"}


class ConfirmIn(BaseModel):
    request_id: str=Field(min_length=64,max_length=64)
    confirmation_code: str=Field(min_length=16,max_length=16)


class SendIn(BaseModel):
    approve_send: bool=False


class CreateEventIn(BaseModel):
    approve_create: bool=False


@router.get('/status')
def status(u=Depends(current_user)): return google.status(u['id'])


@router.post('/authorize/{service}')
def authorize(service:str,u=Depends(current_user)): return google.start(u['id'],service)


@router.get('/begin',include_in_schema=False)
def landing(ticket:str):
    if len(ticket)>200: raise HTTPException(400,'Invalid connection link.')
    service=google.preview(ticket)
    permission={'gmail':'send email only after your separate approval in Scorpions AI',
                'calendar':'read events on calendars you own, without modifying them',
                'calendar_write':'create an event with a reminder on your primary calendar after you approve its exact details. Google grants management of owned calendar events; this application only exposes event creation'}[service]
    html=('<h1>Connect Google securely</h1><p>This connection requests permission to '+permission+'.</p>'
          '<form method="post" action="/api/integrations/google/begin">'
          '<input type="hidden" name="ticket" value="'+escape(ticket,quote=True)+'">'
          '<button type="submit">Continue to Google</button></form>'
          '<p>Continue only if you started this connection from your signed-in Scorpions AI workspace.</p>')
    return HTMLResponse(html,headers=LANDING_HEADERS)


@router.post('/begin',include_in_schema=False)
def begin(ticket:str=Form(min_length=1,max_length=200)):
    url,nonce=google.begin(ticket)
    response=RedirectResponse(url,status_code=303,headers=LANDING_HEADERS)
    response.set_cookie(google.COOKIE,nonce,max_age=600,secure=get_settings().app_env=='production',
                        httponly=True,samesite='lax',path=google.COOKIE_PATH)
    return response


@router.get('/callback',include_in_schema=False)
def callback(request:Request,state:str='',code:str='',error:str=''):
    try:
        confirmation=google.callback(state,request.cookies.get(google.COOKIE),code,error)
        # No provider tokens, state or authorization code are rendered.
        html='<h1>Confirm your Google connection</h1><p>Return to the Scorpions AI workspace where you started connecting. Enter this one-time code there:</p><pre>'+confirmation+'</pre><p>If you did not start this connection, close this page. Do not share this code with anyone.</p>'
        response=HTMLResponse(html,headers=HEADERS)
    except HTTPException as exc:
        response=HTMLResponse('<h1>Google connection incomplete</h1><p>Return to your workspace and start again. No new connection was activated.</p>',status_code=exc.status_code,headers=HEADERS)
    response.delete_cookie(google.COOKIE,path=google.COOKIE_PATH)
    return response


@router.post('/confirm')
def confirm(body:ConfirmIn,u=Depends(current_user)):
    return google.confirm(u['id'],body.request_id,body.confirmation_code)


@router.delete('/{service}')
def disconnect(service:str,u=Depends(current_user)): return google.disconnect(u['id'],service)


@router.get('/calendar/events')
def events(u=Depends(current_user)):
    from app.services.google_actions import calendar_events
    return calendar_events(u['id'])


@router.post('/calendar/events/prepare')
def prepare_event(body:CalendarEventIn,u=Depends(current_user)):
    from app.services.calendar_reminders import prepare_event
    return prepare_event(u['id'],body)


@router.post('/calendar/events/create/{approval_id}')
def create_event(approval_id:int,body:CreateEventIn,u=Depends(current_user)):
    if not body.approve_create: raise HTTPException(422,'Explicit approval is required to create this calendar event.')
    from app.services.calendar_reminders import create_event
    return create_event(u['id'],approval_id)


@router.post('/gmail/drafts/{draft_id}/prepare')
def prepare(draft_id:int,u=Depends(current_user)):
    from app.services.google_actions import prepare_email
    return prepare_email(u['id'],draft_id)


@router.post('/gmail/send/{approval_id}')
def send(approval_id:int,body:SendIn,u=Depends(current_user)):
    if not body.approve_send: raise HTTPException(422,'Explicit approval is required to send this email.')
    from app.services.google_actions import send_email
    return send_email(u['id'],approval_id)
