from playwright.sync_api import sync_playwright
from pathlib import Path
import os, sys, subprocess, tempfile, time, urllib.request, atexit
base='http://127.0.0.1:8765'
folder=Path(__file__).resolve().parents[1]
(folder/'docs').mkdir(exist_ok=True)
tmp=tempfile.TemporaryDirectory()
server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8765'],cwd=folder,env={**os.environ,'DATA_DIR':tmp.name,'COOKIE_SECURE':'false'}, stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
@atexit.register
def cleanup():
    server.terminate()
    try: server.wait(timeout=5)
    except subprocess.TimeoutExpired: server.kill()
    tmp.cleanup()
for _ in range(80):
    try:
        with urllib.request.urlopen(base+'/api/health',timeout=1): break
    except OSError: time.sleep(.25)
else: raise RuntimeError('Demo server could not start.')
def capture(page,name):
    page.screenshot(path=str(folder/'docs'/name),full_page=True)
def login(page,email,password):
    page.goto(base)
    page.get_by_label('Email address').fill(email)
    page.get_by_label('Password').fill(password)
    page.locator('#authForm button[type=submit]').click()
    page.get_by_role('heading',name='Hello, '+('Sanya!' if 'instructor' in email else 'Dev!')).wait_for()
def register(page,name,email,role):
    page.goto(base)
    page.get_by_role('button',name='Register',exact=True).click()
    page.get_by_label('Full name').fill(name)
    page.get_by_label('Email address').fill(email)
    page.get_by_label('Password').fill('DemoPass123!')
    page.get_by_label('I am a').select_option(role)
    page.get_by_role('button',name='Create account').click()
    page.get_by_role('heading',name='Hello, '+name.split()[0]+'!').wait_for()
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    context=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1)
    page=context.new_page()
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(base);page.get_by_role('heading',name='Welcome back').wait_for()
    capture(page,'01-sign-in.png')
    register(page,'Sanya Gupta','instructor@example.test','instructor')
    page.get_by_role('button',name='+ Create course',exact=True).click()
    page.get_by_label('Course title').fill('Database Management Systems')
    page.get_by_label('Category').fill('Computer Science')
    page.get_by_label('Description').fill('Explore database fundamentals, relational keys, normalization, transactions and SQL through source-based assessments.')
    page.locator('#create button[type=submit]').click()
    page.get_by_role('heading',name='Database Management Systems').wait_for()
    page.locator('input[type=file]').set_input_files(str(folder/'sample/DBMS Study Guide.pdf'))
    page.get_by_role('button',name='Upload material').click()
    page.get_by_text('DBMS Study Guide.pdf',exact=True).wait_for()
    page.get_by_role('button',name='Publish course').click()
    page.get_by_text('Published',exact=True).wait_for()
    capture(page,'02-course-workspace.png')
    page.get_by_role('button',name='+ Manual quiz').click()
    page.get_by_label('Quiz title').fill('DBMS essentials')
    page.get_by_label('Duration (minutes)').fill('5')
    page.get_by_role('button',name='Create draft').click()
    page.get_by_role('heading',name='Add another question').wait_for()
    questions=[
      ('Which key uniquely identifies each record?',['Primary key','Foreign key','Index','View'],'A primary key uniquely identifies each record in a database table.'),
      ('Which technique reduces data redundancy?',['Normalization','Replication','Indexing','Partitioning'],'Normalization reduces data redundancy and helps prevent update anomalies.'),
      ('Which SQL command retrieves rows?',['SELECT','DELETE','UPDATE','INSERT'],'SELECT retrieves data from a table.'),
    ]
    for i,(text,opts,quote) in enumerate(questions):
        page.locator('#new_question').fill(text)
        for j,opt in enumerate(opts):page.locator('#new_option'+str(j)).fill(opt)
        page.locator('#new_evidence').fill(quote)
        page.get_by_role('button',name='Add question').click()
        page.get_by_role('heading',name='Question '+str(i+1),exact=True).wait_for()
    capture(page,'03-question-review.png')
    for i in range(3):
        page.get_by_role('button',name='Approve question',exact=True).first.click()
        page.wait_for_function('(n) => document.body.innerText.includes(n + " / 3 approved")',arg=i+1)
    page.get_by_role('button',name='Publish quiz').click()
    page.get_by_text('This quiz is published and cannot be edited.').wait_for()
    # Populate two real draft courses through authenticated API for dashboard screenshot.
    for title,description,category in [
        ('Web Development Essentials','Learn modern web development and REST API fundamentals.','Development'),
        ('Python for Data Science','Practice data cleaning, visualization and statistical analysis.','Data Science')]:
        r=context.request.post(base+'/api/instructor/courses',data={'title':title,'description':description,'category':category})
        assert r.ok,r.text()
    page.get_by_role('button',name='Overview',exact=False).click()
    page.get_by_text('Web Development Essentials').wait_for()
    capture(page,'04-instructor-dashboard.png')
    page.get_by_role('button',name='Sign out',exact=False).click()
    page.get_by_role('heading',name='Welcome back').wait_for()
    register(page,'Dev Student','student@example.test','student')
    page.get_by_role('button',name='Browse courses',exact=False).first.click()
    page.get_by_text('Database Management Systems',exact=True).wait_for()
    capture(page,'05-student-catalog.png')
    page.get_by_role('button',name='Enroll',exact=True).click()
    page.get_by_role('heading',name='Database Management Systems').wait_for()
    page.once('dialog',lambda d:d.accept())
    page.get_by_role('button',name='Start / resume quiz').click()
    page.get_by_role('heading',name='Timed assessment').wait_for()
    for label in ['Primary key','Normalization','SELECT']:
        page.get_by_text(label,exact=True).click()
    capture(page,'06-timed-quiz.png')
    page.once('dialog',lambda d:d.accept())
    page.get_by_role('button',name='Submit assessment').click()
    page.get_by_text('3 / 3 correct',exact=True).wait_for()
    capture(page,'07-quiz-result.png')
    page.get_by_role('button',name='View progress').click()
    page.get_by_role('heading',name='Your progress').wait_for()
    capture(page,'08-student-progress.png')
    assert not errors,errors
    print('Browser UI flow passed; 8 screenshots captured.')
    browser.close()
