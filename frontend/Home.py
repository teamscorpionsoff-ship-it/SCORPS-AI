import os, requests, streamlit as st
import sys
from html import escape
from pathlib import Path
from datetime import datetime,timedelta,time as clock_time
from zoneinfo import ZoneInfo
# Cloud runs this file with frontend/ on its path, not the repository root.
# Resolve our local helper explicitly so startup also works from other cwd values.
FRONTEND_DIR=Path(__file__).resolve().parent
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0,str(FRONTEND_DIR))
from calendar_time import local_event_times
from urllib.parse import urlsplit

st.set_page_config(page_title='Scorpions AI',page_icon='🦂',layout='wide')
API=os.getenv('API_BASE_URL','')
if not API:
    try:
        API=st.secrets.get('API_BASE_URL','')
    except FileNotFoundError:
        API=''
API=(API or 'http://127.0.0.1:8000').rstrip('/')
api_origin=urlsplit(API)
if api_origin.username or api_origin.password or api_origin.query or api_origin.fragment or api_origin.path:
    st.error('API_BASE_URL must contain only the backend origin, with no credentials, path or query.')
    st.stop()
st.markdown('<style>'+Path(__file__).with_name('theme.css').read_text(encoding='utf-8')+'</style>',unsafe_allow_html=True)

def page_heading(title,subtitle):
    st.markdown(f'<div class="page-heading"><div class="eyebrow">YOUR WORKSPACE</div><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>',unsafe_allow_html=True)

def empty_state(title,description):
    st.markdown(f'<div class="empty-state"><div class="empty-symbol">◇</div><strong>{escape(title)}</strong><p>{escape(description)}</p></div>',unsafe_allow_html=True)

def navigate(destination):
    st.session_state.workspace_page=destination
def api(path,method='get',**kw):
    raw=kw.pop('raw',False)
    headers=kw.pop('headers',{}); token=st.session_state.get('token')
    if token: headers['Authorization']='Bearer '+token
    try:
        with st.spinner('Connecting to your workspace. The free backend may take a minute to wake up…'):
            r=getattr(requests,method)(API+path,headers=headers,timeout=(10,90),**kw)
        if r.status_code>=400: st.error(r.json().get('detail','Request failed')); return None
        return r.content if raw else r.json()
    except requests.Timeout: st.error('The backend request timed out. Retry after the Render service finishes waking up.'); return None
    except requests.ConnectionError:
        if api_origin.hostname in ('localhost','127.0.0.1'):
            st.error('The frontend is configured for a local backend. In Manage app → Settings → Secrets, set API_BASE_URL to the public Render origin, then reboot this app.')
        else: st.error('The frontend could not connect to the configured backend. Check API_BASE_URL in Streamlit app settings.')
        return None
    except requests.RequestException: st.error('The backend request failed. Verify the API origin in Streamlit app settings.'); return None
    except ValueError: st.error('The backend returned an unexpected response. Please retry shortly.'); return None

st.sidebar.markdown('<div class="brand"><div class="brand-mark">S</div><div><div class="brand-name">Scorpions<span> AI</span></div><div class="brand-sub">YOUR EVERYDAY ADVANTAGE</div></div></div>',unsafe_allow_html=True)
if 'token' not in st.session_state:
    mode=st.sidebar.radio('Account',['Sign in','Create account'])
    story,account=st.columns([1.15,1],gap='large')
    with story:
        st.markdown('<div class="login-story"><div class="eyebrow">MEET YOUR PERSONAL COMMAND CENTER</div><h1>Big ideas.<br><span>Clearer days.</span></h1><p>Bring your tasks, thoughts, research and everyday work into one focused space.</p><div class="login-tags"><span class="pill">✦ AI assistant</span><span class="pill">◷ Daily planning</span><span class="pill">◇ Personal memory</span></div><div class="orbit" aria-hidden="true"><div class="orbit-ring"></div><div class="orbit-ring second"></div><div class="orbit-core">✦</div><div class="orbit-point"></div></div></div>',unsafe_allow_html=True)
    with account:
        with st.form('auth'):
            welcome='Welcome back.' if mode=='Sign in' else 'Make room for more.'
            st.markdown(f'<div class="form-intro"><h2>{welcome}</h2><p>Sign in to your personal workspace.</p></div>' if mode=='Sign in' else f'<div class="form-intro"><h2>{welcome}</h2><p>Create your personal workspace to get started.</p></div>',unsafe_allow_html=True)
            email=st.text_input('Email',placeholder='you@example.com'); name=st.text_input('Name',placeholder='What should we call you?') if mode=='Create account' else ''
            password=st.text_input('Password',type='password'); go=st.form_submit_button(mode,type='primary',use_container_width=True)
        st.markdown('<div class="privacy-note">Your workspace belongs to you. Google connections are optional, and emails require your explicit approval before sending.</div>',unsafe_allow_html=True)
    if go:
        payload={'email':email,'password':password}
        if mode=='Create account': payload['name']=name
        result=api('/api/auth/'+('login' if mode=='Sign in' else 'register'),'post',json=payload)
        if result: st.session_state.token=result['token']; st.session_state.user=result['user']; st.rerun()
    st.stop()

user=st.session_state.get('user') or api('/api/me') or {'name':'there'}
nav_icons={'Overview':'◈','Assistant':'✦','Tasks':'☑','Planner':'◷','Memory':'◇','Research':'⌕','Documents':'▤','Email & Calendar':'↗','Settings':'⚙'}
page=st.sidebar.radio('Workspace',list(nav_icons),key='workspace_page',format_func=lambda item:nav_icons[item]+'   '+item)
st.sidebar.markdown(f'<div class="sidebar-note">PERSONAL WORKSPACE<br><strong>{escape(user.get("name","user"))}</strong><br>Focus on what moves you forward.</div>',unsafe_allow_html=True)
if st.sidebar.button('Sign out'): st.session_state.clear(); st.rerun()

if page=='Overview':
    tasks=api('/api/tasks') or []; pending=[t for t in tasks if t['status']!='completed']
    status=api('/api/config/status') or {}
    live=status.get('provider')=='groq'
    ai_label='Live Groq' if live else 'Demo mode'
    completed=len(tasks)-len(pending)
    progress=round(completed/len(tasks)*100) if tasks else 0
    st.markdown(f'<div class="hero"><div class="eyebrow">LESS FRICTION. MORE MOMENTUM.</div><h1>Your day, with a little<br>more possibility.</h1><p>Good to see you, {escape(user.get("name","there"))}. Pick up where you left off, or make space for something new.</p><div class="hero-bottom"><span class="pill {"live" if live else ""}"><span class="status-dot"></span>{ai_label}</span><span class="pill">Your personal workspace</span></div></div>',unsafe_allow_html=True)
    st.markdown(f'<div class="metric-grid"><div class="metric-card"><div class="metric-label">ON YOUR RADAR</div><div class="metric-value">{len(pending):02d}</div><div class="metric-foot">Active tasks to move forward</div></div><div class="metric-card"><div class="metric-label">MOMENTUM</div><div class="metric-value mint">{completed:02d}</div><div class="metric-foot">Tasks completed · {progress}% of your list</div><div class="progress-track"><div class="progress-fill" style="width:{progress}%"></div></div></div><div class="metric-card"><div class="metric-label">YOUR ASSISTANT</div><div class="metric-value">{"Live AI" if live else "Demo"}</div><div class="metric-foot">{"Powered by Groq" if live else "Credential-free demo available"}</div></div></div>',unsafe_allow_html=True)
    st.markdown('<div class="section-label">Where do we start?<small>MAKE YOUR NEXT MOVE</small></div>',unsafe_allow_html=True)
    for col,icon,title,copy,button,target in zip(st.columns(3),['✦','☑','◷'],['Think it through','Clear your head','Find your focus'],['A fresh perspective, an explanation, or help with your next idea.','Turn everything on your mind into a list you can act on.','Bring your active tasks into a tentative plan for the day.'],['Open assistant ↗','Manage tasks ↗','Build my plan ↗'],['Assistant','Tasks','Planner']):
        with col:
            with st.container(border=True):
                st.markdown(f'<div class="launch-icon">{icon}</div><div class="launch-title">{title}</div><div class="launch-copy">{copy}</div>',unsafe_allow_html=True)
                st.button(button,key='launch_'+target,on_click=navigate,args=(target,),use_container_width=True)
    st.markdown('<div class="section-label">On your radar<small>YOUR NEXT FIVE TASKS</small></div>',unsafe_allow_html=True)
    if pending:
        for task in pending[:5]:
            st.markdown(f'<div class="task-preview"><div class="task-check"></div><div><div class="task-name">{escape(task["title"])}</div><div class="task-meta">{escape(task.get("due_date") or "No due date")} · {escape(task.get("status","pending").replace("_"," "))}</div></div><span class="task-badge">{escape(task.get("priority","medium"))}</span></div>',unsafe_allow_html=True)
    else: empty_state('A little breathing room.','Your active list is clear. Add a task whenever you are ready for the next thing.')
elif page=='Assistant':
    page_heading('A good place to think.','Explore an idea, untangle a question, or get a fresh perspective.')
    status=api('/api/config/status') or {}
    live=status.get('provider')=='groq'
    st.caption('Live Groq chat. Messages are sent to Groq; no email, calendar or task actions are executed from chat.' if live else 'AI demo uses deterministic actions. Live AI is not enabled in this deployment.')
    if 'chat' not in st.session_state:
        history=api('/api/chat/history')
        if history is None:
            st.info('Chat history could not be loaded. Retry before sending another message.')
            st.stop()
        st.session_state.chat=history
    for msg in st.session_state.chat: st.chat_message(msg['role']).write(msg['content'])
    prompt=st.chat_input('What would you like help with?')
    if prompt:
        result=api('/api/chat','post',json={'message':prompt})
        if result:
            st.session_state.chat.append({'role':'user','content':prompt})
            st.session_state.chat.append({'role':'assistant','content':result['reply']})
            st.rerun()
        else:
            st.warning('No completed response was added. Your message is below so you can copy it and retry.')
            st.code(prompt,language=None)
elif page=='Tasks':
    page_heading('Make room for what matters.','Capture the details. Choose a priority. Take the next step.')
    with st.form('new_task',clear_on_submit=True):
        title=st.text_input('Task'); cols=st.columns(3); due=cols[0].text_input('Due date (YYYY-MM-DD)'); priority=cols[1].selectbox('Priority',['low','medium','high','urgent']); duration=cols[2].number_input('Estimated minutes',min_value=0,step=15)
        desc=st.text_area('Notes'); submit=st.form_submit_button('Add task')
    if submit and title:
        if api('/api/tasks','post',json={'title':title,'due_date':due or None,'priority':priority,'duration':int(duration) or None,'description':desc}): st.rerun()
    items=api('/api/tasks') or []
    for t in items:
        cols=st.columns([5,1,1]); cols[0].write(f"**{t['title']}** · {t['priority']} · {t['status']} · {t.get('due_date') or 'No due date'}")
        if t['status']!='completed' and cols[1].button('Complete',key=f"done{t['id']}"):
            t.update(status='completed'); api(f"/api/tasks/{t['id']}",'put',json={k:t.get(k) for k in ('title','description','priority','status','due_date','duration','category')}); st.rerun()
        if cols[2].button('Delete',key=f"del{t['id']}"): api(f"/api/tasks/{t['id']}",'delete'); st.rerun()
    if not items: st.info('No tasks yet. Use the form above to add your first.')
elif page=='Planner':
    page_heading('A little structure. More focus.','A tentative schedule built from your active tasks. Nothing is added to Google Calendar.')
    st.info('Missing durations are estimated as 60 minutes. This plan does not modify your calendar.')
    result=api('/api/plan')
    if result:
        if result['items']: st.dataframe(result['items'],use_container_width=True,hide_index=True)
        else: st.success('No active tasks to plan.')
elif page=='Memory':
    page_heading('Keep the useful things close.','Save the details you choose to remember. Remove them whenever you want.')
    with st.form('memory'): content=st.text_area('Memory to save'); save=st.form_submit_button('Save memory')
    if save and content:
        if api('/api/memories','post',json={'content':content}): st.rerun()
    for m in api('/api/memories') or []:
        a,b=st.columns([8,1]); a.write(m['content'])
        if b.button('Delete',key='mem'+str(m['id'])): api('/api/memories/'+str(m['id']),'delete'); st.rerun()
elif page=='Research':
    page_heading('Follow your curiosity.','Find a starting point, explore the sources, and build your understanding.')
    status=api('/api/config/status') or {}
    st.caption('Wikipedia encyclopedia search. Your query is sent to Wikipedia. This is not general web or breaking-news search; no AI-generated citations are used.')
    with st.form('research_search'):
        topic=st.text_input('Search Wikipedia',max_chars=300)
        search=st.form_submit_button('Search sources',disabled=not status.get('search_connected'))
    if not status.get('search_connected'): st.info('Encyclopedia search is disconnected.')
    if search:
        st.session_state.pop('research_results',None)
        result=api('/api/research/search','post',json={'query':topic})
        if result:
            st.session_state.research_results=result
    if st.session_state.get('research_results'):
        result=st.session_state.research_results
        st.caption('Results for: '+result['query'])
        if not result['sources']: st.info('No matching encyclopedia articles. Try different search terms.')
        for source in result['sources']:
            st.subheader(source['title'])
            st.write(source['snippet'])
            st.link_button('Open Wikipedia source',source['url'])
        st.caption('Retrieved: '+result['retrieved_at'])
    st.subheader('Read public source pages (HTTPS only)'); url=st.text_input('Source URL');
    if st.button('Read source',disabled=not url):
        sources=api('/api/research/read','post',json={'urls':[url]})
        if sources:
            for source in sources:
                st.markdown(f"### {source['title'] or source['final_url']}")
                st.caption(source.get('canonical_url') or source['final_url'])
                if source.get('error'): st.error(source['error'])
                st.write(source.get('text') or 'No readable text extracted.')
elif page=='Documents':
    page_heading('Your reference shelf.','A private home for the documents you choose to share with this workspace.')
    f=st.file_uploader('Upload PDF, DOCX, TXT, MD or CSV',type=['pdf','docx','txt','md','csv'])
    if f and st.button('Upload document'):
        if api('/api/documents','post',files={'file':(f.name,f.getvalue(),f.type)}): st.rerun()
    docs=api('/api/documents') or []
    st.dataframe(docs,use_container_width=True,hide_index=True)
    for doc in docs:
        a,b=st.columns([4,1])
        if a.button('Prepare download: '+doc['name'],key='download'+str(doc['id'])):
            content=api(f"/api/documents/{doc['id']}/original",raw=True)
            if content is not None: a.download_button('Download original',content,file_name=doc['name'],key='file'+str(doc['id']))
        if b.button('Delete',key='document'+str(doc['id'])):
            if api(f"/api/documents/{doc['id']}",'delete'): st.rerun()
elif page=='Email & Calendar':
    page_heading('Stay connected. Stay in control.','Your messages and calendar, with a clear boundary between preparing and acting.')
    google=api('/api/integrations/google/status') or {}
    if not google.get('configured'):
        st.info('Google connection is not available yet. Your drafts still work; the app operator must finish Google setup.')
    st.caption('Gmail sends and Calendar event creation each require your exact approval. Calendar reading stays read-only. Google data is not sent to the AI model.')
    if st.session_state.pop('calendar_created_notice',False): st.success('Google Calendar accepted your event and popup reminder.')
    for service,label in [('gmail','Gmail sending'),('calendar','Calendar reading'),('calendar_write','Calendar reminders')]:
        connected=google.get(service+'_connected',False)
        st.subheader(label)
        st.caption('Connected' if connected else 'Disconnected')
        if service=='calendar_write': st.caption('Optional separate permission to manage events you own. This app uses it only to create events you review; it does not edit or delete existing events.')
        if connected:
            if st.button('Disconnect '+label,key='disconnect_'+service):
                if api('/api/integrations/google/'+service,'delete'): st.rerun()
        elif google.get('configured'):
            if st.button('Connect '+label,key='connect_'+service):
                request=api('/api/integrations/google/authorize/'+service,'post')
                if request: st.session_state['google_request_'+service]=request
            request=st.session_state.get('google_request_'+service)
            if request:
                st.link_button('Continue securely with Google',request['url'])
                st.caption('After Google approval, copy the one-time code from the callback page and confirm it here. Do not share it in chat.')
                code=st.text_input('One-time connection code',type='password',key='google_code_'+service)
                if st.button('Confirm '+label,key='confirm_'+service):
                    result=api('/api/integrations/google/confirm','post',json={'request_id':request['request_id'],'confirmation_code':code})
                    if result:
                        del st.session_state['google_request_'+service]
                        st.rerun()
    if google.get('calendar_connected') and st.button('Read next seven days of calendar events'):
        events=api('/api/integrations/google/calendar/events')
        if events is not None: st.session_state.google_events=events['events']
    if google.get('calendar_connected') and 'google_events' in st.session_state:
        if st.session_state.google_events: st.dataframe(st.session_state.google_events,use_container_width=True,hide_index=True)
        else: st.info('No events returned for the next seven days.')
    st.subheader('Create an event with a reminder')
    st.caption('Creates one private event on your primary Google calendar, with a popup reminder and no guests. Notification delivery depends on your Google Calendar app and device settings.')
    if not google.get('calendar_write_connected'):
        st.info('Connect Calendar reminders above to enable event creation. Your existing read-only connection is unchanged.')
    else:
        tomorrow=(datetime.now(ZoneInfo('Asia/Kolkata'))+timedelta(days=1)).date()
        with st.form('calendar_event'):
            event_title=st.text_input('Event title',max_chars=200)
            start_col,end_col=st.columns(2)
            start_date=start_col.date_input('Start date',value=tomorrow)
            start_time=start_col.time_input('Start time',value=clock_time(9,0))
            end_date=end_col.date_input('End date',value=tomorrow)
            end_time=end_col.time_input('End time',value=clock_time(9,30))
            event_zone=st.text_input('Event time zone',value='Asia/Kolkata',help='An IANA time zone. Dates and times above are interpreted in this zone.')
            reminder_minutes=st.number_input('Remind me before (minutes)',min_value=0,max_value=40320,value=10,step=5)
            event_description=st.text_area('Event notes',max_chars=3000)
            prepare=st.form_submit_button('Review event and reminder')
        if prepare:
            st.session_state.pop('calendar_event_preview',None)
            try:
                starts_at,ends_at=local_event_times(start_date,start_time,end_date,end_time,event_zone)
            except ValueError as error: st.error(str(error))
            else:
                preview=api('/api/integrations/google/calendar/events/prepare','post',json={'title':event_title,'description':event_description,'starts_at':starts_at,'ends_at':ends_at,'time_zone':event_zone,'reminder_minutes':int(reminder_minutes)})
                if preview: st.session_state.calendar_event_preview=preview
        if st.session_state.get('calendar_event_preview'):
            preview=st.session_state.calendar_event_preview
            with st.container(border=True):
                st.subheader('Exact event awaiting your approval')
                st.write('Title: '+preview['title'])
                st.write('Starts: '+preview['starts_at'])
                st.write('Ends: '+preview['ends_at'])
                st.write('Time zone: '+preview['time_zone'])
                st.write('Popup reminder: '+str(preview['reminder_minutes'])+' minutes before')
                st.caption('Destination: primary Google calendar · Private event · No guests')
                if preview['description']: st.text(preview['description'])
                create_approved=st.checkbox('I approve creating this exact event and reminder now',key='event_check_'+str(preview['approval_id']))
                if st.button('Create approved event',disabled=not create_approved,type='primary'):
                    result=api('/api/integrations/google/calendar/events/create/'+str(preview['approval_id']),'post',json={'approve_create':True})
                    del st.session_state.calendar_event_preview
                    if result:
                        st.session_state.calendar_created_notice=True
                        st.rerun()
                    else: st.warning('Check Google Calendar before preparing another event. This approval cannot be retried automatically.')
        st.link_button('Open Google Calendar','https://calendar.google.com/calendar/u/0/r')
    with st.form('draft'):
        recipient=st.text_input('Recipient (optional)'); subject=st.text_input('Subject'); body=st.text_area('Draft message',height=180); saved=st.form_submit_button('Save draft')
    if saved:
        result=api('/api/drafts','post',json={'recipient':recipient,'subject':subject,'body':body})
        if result: st.success('Draft saved. Nothing was sent.')
    st.subheader('Saved drafts')
    for d in api('/api/drafts') or []:
        with st.expander(d['subject'] or '(no subject)'):
            st.caption(d.get('recipient') or 'No recipient'); st.write(d['body'])
            if st.button('Delete draft',key='draft'+str(d['id'])): api('/api/drafts/'+str(d['id']),'delete'); st.rerun()
            if google.get('gmail_connected') and st.button('Review this email for sending',key='prepare'+str(d['id'])):
                preview=api('/api/integrations/google/gmail/drafts/'+str(d['id'])+'/prepare','post')
                if preview: st.session_state.google_send_preview=preview
    if google.get('gmail_connected') and st.session_state.get('google_send_preview'):
        preview=st.session_state.google_send_preview
        st.subheader('Exact email awaiting your approval')
        st.write('To: '+preview['recipient'])
        st.write('Subject: '+preview['subject'])
        st.text(preview['body'])
        approve=st.checkbox('I approve sending this exact email now',key='send_check'+str(preview['approval_id']))
        if st.button('Send approved email',disabled=not approve):
            result=api('/api/integrations/google/gmail/send/'+str(preview['approval_id']),'post',json={'approve_send':True})
            del st.session_state.google_send_preview
            if result: st.success('Gmail accepted the message.')
            else: st.warning('Check your Sent mail before preparing another send. This operation will not be retried automatically.')
    st.subheader('Pending approvals')
    for item in api('/api/approvals') or []:
        if item['status']=='pending':
            a,b,c=st.columns([5,1,1]); a.write(item['action'])
            if item['action'] in ('google_send_email','google_create_event'): b.caption('Use the exact email or event review above.')
            elif b.button('Approve',key='approve'+str(item['id'])): api(f"/api/approvals/{item['id']}/approve",'post'); st.rerun()
            if c.button('Reject',key='reject'+str(item['id'])): api(f"/api/approvals/{item['id']}/reject",'post'); st.rerun()
    st.caption('Gmail sends and Calendar creation use only their exact reviews above. Other approvals are recorded without executing external actions.')
elif page=='Settings':
    page_heading('Your workspace, at a glance.','See what is available and how your workspace is configured.')
    status=api('/api/config/status') or {}
    a,b,c=st.columns(3)
    a.metric('Assistant','Live Groq' if status.get('provider')=='groq' else 'Demo')
    b.metric('Research','Connected' if status.get('search_connected') else 'Disconnected')
    c.metric('Environment',str(status.get('mode','Unknown')).capitalize())
    st.info('Google connections are managed in Email & Calendar. Provider secrets are managed securely by the app operator, never through this page.')
    with st.expander('Technical configuration'):
        st.json(status)
