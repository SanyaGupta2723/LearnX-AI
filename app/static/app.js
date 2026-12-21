'use strict';
const root = document.querySelector('#root');
const toastEl = document.querySelector('#toast');
let user = null, authMode = 'login', currentPage = '', toastTimeout, timer, activeAttempt, selected = {};
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const logo = '<div class="logo"><span class="logo-mark">L✦</span><span>LearnX <em>AI</em></span></div>';
const btn = (label, action, type='') => '<button type="button" class="btn '+type+'" onclick="'+action+'">'+label+'</button>';
const badge=(label,kind='')=>'<span class="badge '+kind+'">'+esc(label)+'</span>';
const field=(label,name,type='text',value='',more='')=>'<div class="field"><label for="'+name+'">'+esc(label)+'</label><input id="'+name+'" name="'+name+'" type="'+type+'" value="'+esc(value)+'" '+more+'></div>';
const area=(label,name,value='',more='')=>'<div class="field"><label for="'+name+'">'+esc(label)+'</label><textarea id="'+name+'" name="'+name+'" '+more+'>'+esc(value)+'</textarea></div>';
const empty=(title,body)=>'<div class="empty"><strong>'+esc(title)+'</strong>'+esc(body)+'</div>';
const heading=(title,description,action='')=>'<div class="heading"><div><h1>'+esc(title)+'</h1><p>'+esc(description)+'</p></div>'+action+'</div>';
const stat=(label,value)=>'<div class="stat"><span>'+esc(label)+'</span><b>'+esc(value)+'</b></div>';
const back=(label,action)=>'<button class="back" onclick="'+action+'">← '+label+'</button>';
const json = (method, data={})=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
const dataForm=form=>Object.fromEntries(new FormData(form));
function toast(message,error=false){
  toastEl.textContent=message; toastEl.className='toast'+(error?' err':'');
  clearTimeout(toastTimeout);toastTimeout=setTimeout(()=>{toastEl.className='';},5500);
}
async function api(path,opts={}){
  const r=await fetch('/api'+path,opts);
  let d;try{d=await r.json()}catch{throw Error('Unexpected server response.')}
  if(!r.ok){if(r.status===401 && user){user=null;renderAuth();}throw Error(typeof d.detail==='string'?d.detail:Array.isArray(d.detail)?d.detail.map(e=>e.msg).join('; '):'Request failed.')}
  return d;
}
function task(fn){return async(...args)=>{try{await fn(...args)}catch(e){toast(e.message,true)}}}
function bind(id,fn){
  document.getElementById(id).addEventListener('submit',async e=>{
    e.preventDefault();const form=e.currentTarget,b=form.querySelector('button[type="submit"]'),old=b?.textContent;
    if(b){b.disabled=true;b.textContent='Please wait…'}
    try{await fn(form)}catch(err){toast(err.message,true)}
    finally{if(b){b.disabled=false;b.textContent=old}}
  });
}
function renderAuth(){
  clearInterval(timer);
  root.innerHTML='<div class="auth"><section class="auth-left">'+logo+'<div class="auth-intro"><h1>Make knowledge<br>measurable.</h1><p>Transform study material into meaningful, source-grounded assessments. Teach with confidence. Learn with purpose.</p><div class="auth-preview">'+badge('LEARNX AI WORKSPACE','violet')+'<h3>From materials to mastery</h3><span>01 &nbsp; Upload study materials</span><span>02 &nbsp; Generate and review questions with AI</span><span>03 &nbsp; Publish, practice, and track progress</span></div></div></section><section class="auth-right"><div class="auth-form"><h2>'+ (authMode==='login'?'Welcome back':'Create your account')+'</h2><p>'+ (authMode==='login'?'Sign in to your learning workspace.':'Choose your role and start learning or teaching.')+'</p><div class="tabs"><button class="'+(authMode==='login'?'active':'')+'" onclick="switchAuth(\'login\')">Sign in</button><button class="'+(authMode==='register'?'active':'')+'" onclick="switchAuth(\'register\')">Register</button></div><form id="authForm">'+(authMode==='register'?field('Full name','name','text','','required minlength="2" maxlength="80"'):'')+field('Email address','email','email','','required autocomplete="email" placeholder="you@example.com"')+field('Password','password','password','','required minlength="8" autocomplete="'+(authMode==='login'?'current-password':'new-password')+'" placeholder="Minimum 8 characters"')+(authMode==='register'?'<div class="field"><label for="role">I am a</label><select id="role" name="role"><option value="student">Student — learn and take quizzes</option><option value="instructor">Instructor — create and publish courses</option></select></div>':'')+'<button type="submit" class="btn full">'+(authMode==='login'?'Sign in':'Create account')+'</button></form></div></section></div>';
bind('authForm', async form => {
    const result = await api(
        '/' + authMode,
        json('POST', dataForm(form))
    );

    if (authMode === 'register') {
        authMode = 'login';
        renderAuth();
        toast('Registration successful! Please sign in.');
    } else {
        user = result;
        toast('Welcome, ' + user.name + '!');
        await home();
    }
});}
function switchAuth(mode){authMode=mode;renderAuth()}
function shell(page,body){
  currentPage=page;
  const teacher=user.role==='instructor';
  const nav=teacher?[['Overview','▦','home()'],['My courses','▤','showCourses()'],['Create course','＋','newCourse()']]:[['Overview','▦','home()'],['Browse courses','▤','catalog(false)'],['My learning','◇','catalog(true)'],['Progress','▥','showProgress()']];
  root.innerHTML='<div class="shell"><aside class="sidebar">'+logo+'<div class="navlabel">Workspace</div><nav class="nav">'+nav.map(([label,icon,action])=>'<button class="'+(page===label?'active':'')+'" onclick="'+action+'"><span class="ni">'+icon+'</span>'+label+'</button>').join('')+'</nav><div class="sidebottom"><div class="userbox"><span class="avatar">'+esc(user.name.slice(0,2).toUpperCase())+'</span><div><b>'+esc(user.name)+'</b><small>'+esc(user.role)+'</small></div></div><button class="logout" onclick="logout()">↪ &nbsp; Sign out</button></div></aside><main class="main"><header class="topbar"><strong>'+esc(page)+'</strong><small>'+ (teacher?'Instructor workspace':'Student workspace')+'</small></header><div class="mainbody">'+body+'</div></main></div>';
  window.scrollTo(0,0);
}
const logout=task(async()=>{await api('/logout',json('POST'));user=null;authMode='login';renderAuth()});
const home=task(async()=>{
  clearInterval(timer);
  if(user.role==='instructor'){
    const courses=await api('/instructor/courses');
    shell('Overview',heading('Hello, '+user.name.split(' ')[0]+'!','Here’s what’s happening in your learning workspace.')+
      '<section class="hero"><div><h2>Turn your lessons into assessments.</h2><p>Upload a document, let AI draft questions, and publish only after your review.</p></div>'+btn('+ Create course','newCourse()')+'</section>'+
      '<div class="stats">'+stat('Your courses',courses.length)+stat('Published courses',courses.filter(c=>c.published).length)+stat('Quiz drafts & assessments',courses.reduce((a,c)=>a+c.quizzes,0))+stat('Total enrollments',courses.reduce((a,c)=>a+c.students,0))+'</div><div class="section"><h2>Your courses</h2>'+btn('View all','showCourses()','secondary small')+'</div>'+courseGrid(courses,true));
  }else{
    const cs=await api('/student/courses'),progress=await api('/student/progress');
    const average=progress.length?Math.round(progress.reduce((acc,p)=>acc+(p.score/p.total*100),0)/progress.length):0;
    shell('Overview',heading('Hello, '+user.name.split(' ')[0]+'!','Pick up where you left off and keep growing.')+
      '<section class="hero"><div><h2>Your next lesson starts here.</h2><p>Find a course, review instructor materials and test your understanding with timed quizzes.</p></div>'+btn('Browse courses','catalog(false)')+'</section>'+
      '<div class="stats">'+stat('Enrolled courses',cs.filter(c=>c.enrolled).length)+stat('Available courses',cs.length)+stat('Quizzes attempted',progress.length)+stat('Average score',average+'%')+'</div><div class="section"><h2>Continue learning</h2>'+btn('My learning','catalog(true)','secondary small')+'</div>'+courseGrid(cs.filter(c=>c.enrolled),false));
  }
});
function courseGrid(courses,teacher){
  if(!courses.length)return empty(teacher?'No courses yet':'No courses to show',teacher?'Create your first course to begin.':'Browse published courses and enroll to get started.');
  return '<div class="grid">'+courses.map(c=>'<article class="course"><div class="course-icon"><span>◫</span>'+badge(c.category)+'</div><div class="course-title">'+esc(c.title)+'</div><p class="desc">'+esc(c.description)+'</p><div class="course-meta"><span>▤ '+c.materials+' materials</span><span>◇ '+c.quizzes+' quizzes</span></div><div class="course-footer">'+ (teacher?badge(c.published?'Published':'Draft',c.published?'ok':''):badge(c.enrolled?'Enrolled':c.instructor,c.enrolled?'ok':''))+
    (teacher?btn('Manage →','manageCourse('+c.id+')','secondary small'):c.enrolled?btn('Open →','learnCourse('+c.id+')','secondary small'):btn('Enroll','enroll('+c.id+')','small'))+'</div></article>').join('')+'</div>';
}
const showCourses=task(async()=>shell('My courses',heading('My courses','Manage your courses, study materials and assessments.',btn('+ Create course','newCourse()'))+courseGrid(await api('/instructor/courses'),true)));
function newCourse(){
  shell('Create course',back('Back to courses','showCourses()')+heading('Create a course','Give your course a title and a short description.')+'<div class="panel"><form id="create">'+field('Course title','title','text','','required minlength="3" maxlength="100" placeholder="Introduction to databases"')+field('Category','category','text','','required minlength="2" maxlength="60" placeholder="Computer Science"')+area('Description','description','','required minlength="10" maxlength="1500" placeholder="Describe what students will learn"')+'<button class="btn" type="submit">Create course</button></form></div>');
  bind('create',async f=>{const result=await api('/instructor/courses',json('POST',dataForm(f)));toast('Course created.');await manageCourse(result.id)});
}
const manageCourse=task(async cid=>{
  const c=await api('/instructor/courses/'+cid);
  let materials=c.materials.map(m=>'<div class="listrow"><div class="row"><span class="fileicon">'+esc(m.filename.split('.').pop().toUpperCase())+'</span><div><strong>'+esc(m.filename)+'</strong><div class="muted">'+Math.max(1,Math.round(m.size/1024))+' KB</div></div></div><a href="/api/materials/'+m.id+'/download">Download</a></div>').join('');
  let quizzes=c.quizzes.map(q=>'<div class="listrow"><div><div class="row wrap"><strong>'+esc(q.title)+'</strong>'+badge(q.published?'Published':'Draft',q.published?'ok':'')+badge(q.origin==='gemini'?'Gemini AI':'Manual',q.origin==='gemini'?'violet':'')+'</div><div class="muted">'+q.question_count+' questions · '+q.approved_count+' approved · '+q.duration+' min</div></div>'+btn(q.published?'View':'Review →','reviewQuiz('+q.id+')','secondary small')+'</div>').join('');
  shell('My courses',back('Back to courses','showCourses()')+heading(c.title,c.description,c.published?badge('Published','ok'):btn('Publish course','publishCourse('+cid+')'))+
  '<div class="stats">'+stat('Materials',c.materials.length)+stat('Assessments',c.quizzes.length)+stat('Enrollments',c.students)+stat('Status',c.published?'Live':'Draft')+'</div>'+
  '<section class="panel"><h2>Study materials</h2><p class="desc">Upload a PDF, DOCX or DOC. Maximum file size: 10 MB.</p><form id="upload" class="row wrap" style="margin-top:16px"><div class="field" style="flex:1;margin:0"><input aria-label="Study material" name="file" type="file" accept=".pdf,.docx,.doc" required></div><button type="submit" class="btn">Upload material</button></form>'+ (materials||'<p class="muted">No materials uploaded.</p>')+'</section>'+
  '<section class="panel"><div class="row between"><h2>✦ Generate with AI</h2>'+badge('Source-grounded','violet')+'</div><p class="desc">Gemini generates draft MCQs from your uploaded materials. Review the source evidence before approving. Extracted text is sent to the configured Gemini service.</p><form id="generate" style="margin-top:17px"><div class="three">'+field('Quiz title','title','text','','required minlength="3" maxlength="100" placeholder="Chapter 1 assessment"')+field('Questions','count','number',5,'required min="1" max="15"')+field('Duration (minutes)','duration','number',10,'required min="1" max="120"')+'</div><button type="submit" class="btn" '+(!c.materials.length?'disabled':'')+'>✦ Generate quiz</button></form></section>'+
  '<section class="panel"><div class="row between wrap"><h2>Assessments</h2>'+btn('+ Manual quiz','newManual('+cid+')','secondary small')+'</div>'+ (quizzes||'<p class="muted">No assessments yet.</p>')+'</section>');
  bind('upload',async f=>{await api('/instructor/courses/'+cid+'/materials',{method:'POST',body:new FormData(f)});toast('Study material uploaded and extracted.');await manageCourse(cid)});
  bind('generate',async f=>{const d=dataForm(f);d.count=+d.count;d.duration=+d.duration;const res=await api('/instructor/courses/'+cid+'/generate',json('POST',d));toast(res.accepted+' grounded questions drafted. '+res.rejected+' rejected by guardrails.');await reviewQuiz(res.id)});
});
const publishCourse=task(async cid=>{await api('/instructor/courses/'+cid+'/publish',json('POST'));toast('Course published.');await manageCourse(cid)});
function newManual(cid){
  shell('My courses',back('Back to course','manageCourse('+cid+')')+heading('Create a manual assessment','Add questions and verifiable source evidence yourself.')+'<div class="panel"><form id="manual">'+field('Quiz title','title','text','','required minlength="3" maxlength="100"')+field('Duration (minutes)','duration','number',10,'required min="1" max="120"')+'<button class="btn" type="submit">Create draft</button></form></div>');
  bind('manual',async f=>{let d=dataForm(f);d.duration=+d.duration;let result=await api('/instructor/courses/'+cid+'/quizzes',json('POST',d));await reviewQuiz(result.id)});
}
function questionFields(q,materials,uid){
  const v=q||{question:'',options:['','','',''],correct_index:0,material_id:materials[0]?.id,evidence:''};
  // Use scoped input names and unique IDs; IDs are used for accessible labels.
  const inp=(label,name,value)=>field(label,uid+'_'+name,'text',value,'required maxlength="250"');
  return area('Question',uid+'_question',v.question,'required minlength="10" maxlength="600"')+
    '<div class="two">'+v.options.map((o,i)=>inp('Option '+String.fromCharCode(65+i),'option'+i,o)).join('')+'</div>'+
    '<div class="two"><div class="field"><label for="'+uid+'_correct">Correct option</label><select id="'+uid+'_correct" name="'+uid+'_correct">'+v.options.map((o,i)=>'<option value="'+i+'" '+(v.correct_index===i?'selected':'')+'>Option '+String.fromCharCode(65+i)+'</option>').join('')+'</select></div><div class="field"><label for="'+uid+'_material">Source material</label><select id="'+uid+'_material" name="'+uid+'_material">'+materials.map(m=>'<option value="'+m.id+'" '+(v.material_id===m.id?'selected':'')+'>'+esc(m.filename)+'</option>').join('')+'</select></div></div>'+
    area('Exact evidence quote (must contain the correct answer)',uid+'_evidence',v.evidence,'required minlength="15" maxlength="1000"');
}
function questionData(f,uid){
  let d=dataForm(f);
  return {question:d[uid+'_question'],options:[0,1,2,3].map(i=>d[uid+'_option'+i]),correct_index:+d[uid+'_correct'],material_id:+d[uid+'_material'],evidence:d[uid+'_evidence']};
}
const reviewQuiz=task(async id=>{
  const q=await api('/instructor/quizzes/'+id),approved=q.questions.filter(x=>x.approved).length;
  const qs=q.questions.map((x,i)=>{
    let uid='q'+x.id;
    return '<article class="panel question"><div class="row between wrap"><h3>Question '+(i+1)+'</h3>'+badge(x.approved?'Approved':'Needs review',x.approved?'ok':'')+'</div>'+
      (q.published?'<p><b>'+esc(x.question)+'</b></p>'+x.options.map((o,j)=>'<div class="choice">'+esc(String.fromCharCode(65+j)+'. '+o)+(j===x.correct_index?' '+badge('Correct','ok'):'')+'</div>').join('')+'<div class="evidence">'+esc(x.evidence)+'</div>':
      '<form id="'+uid+'">'+questionFields(x,q.materials,uid)+'<div class="row wrap"><button class="btn secondary small" type="submit">Save edits</button>'+btn(x.approved?'Unapprove':'Approve question','approve('+id+','+x.id+','+(!x.approved)+')',x.approved?'secondary small':'small')+btn('Remove','removeQuestion('+id+','+x.id+')','danger small')+'</div></form>')+'</article>';
  }).join('');
  shell('My courses',back('Back to course','manageCourse('+q.course_id+')')+heading(q.title,q.duration+' minute assessment · '+q.questions.length+' questions · '+(q.origin==='gemini'?'Gemini generated':'Manually created'),q.published?badge('Published','ok'):btn('Publish quiz','publishQuiz('+id+')'))+
    '<div class="panel"><div class="row between"><h2>Review progress</h2><strong>'+approved+' / '+q.questions.length+' approved</strong></div><div class="progressbar"><i style="width:'+(q.questions.length?Math.round(approved/q.questions.length*100):0)+'%"></i></div><p class="desc" style="margin-top:10px">'+(q.published?'This quiz is published and cannot be edited.':'Check each question against its source, save any edits, and approve before publishing.')+'</p></div>'+
    (!q.published?'<div class="panel"><h2>Source reference</h2><p class="desc">View the extracted text to verify evidence or draft a manual question.</p>'+q.materials.map(m=>'<details class="details" ontoggle="showSource(this,'+m.id+')"><summary>'+esc(m.filename)+'</summary><pre>Loading…</pre></details>').join('')+'</div>':'')+qs+
    (!q.published?'<div class="panel"><h2>Add another question</h2><form id="newQuestion">'+questionFields(null,q.materials,'new')+'<button class="btn" type="submit">Add question</button></form></div>':''));
  if(!q.published){
    q.questions.forEach(x=>bind('q'+x.id,async f=>{await api('/instructor/quizzes/'+id+'/questions/'+x.id,json('PUT',questionData(f,'q'+x.id)));toast('Edits saved. Reapprove this question.');await reviewQuiz(id)}));
    bind('newQuestion',async f=>{await api('/instructor/quizzes/'+id+'/questions',json('POST',questionData(f,'new')));toast('Question added.');await reviewQuiz(id)});
  }
});
const showSource=task(async(el,mid)=>{if(el.open&&!el.dataset.loaded){const d=await api('/instructor/materials/'+mid+'/text');el.querySelector('pre').textContent=d.text;el.dataset.loaded='yes'}});
const approve=task(async(qid,question,approved)=>{await api('/instructor/quizzes/'+qid+'/questions/'+question,json('PATCH',{approved}));toast(approved?'Question approved.':'Approval removed.');await reviewQuiz(qid)});
const removeQuestion=task(async(qid,question)=>{if(!confirm('Remove this question from the draft?'))return;await api('/instructor/quizzes/'+qid+'/questions/'+question,{method:'DELETE'});await reviewQuiz(qid)});
const publishQuiz=task(async id=>{await api('/instructor/quizzes/'+id+'/publish',json('POST'));toast('Quiz published.');await reviewQuiz(id)});
const catalog=task(async enrolled=>{clearInterval(timer);let cs=await api('/student/courses');shell(enrolled?'My learning':'Browse courses',heading(enrolled?'My learning':'Browse courses',enrolled?'Access your enrolled courses and assessments.':'Discover published courses and start learning.')+courseGrid(enrolled?cs.filter(c=>c.enrolled):cs,false))});
const enroll=task(async id=>{await api('/student/courses/'+id+'/enroll',json('POST'));toast('Enrollment successful.');await learnCourse(id)});
const learnCourse=task(async id=>{
  clearInterval(timer);const c=await api('/student/courses/'+id);
  shell('My learning',back('Back to my learning','catalog(true)')+heading(c.title,c.description,badge('Enrolled','ok'))+
  '<div class="panel"><h2>Study materials</h2><p class="desc">Download the instructor-provided documents before taking an assessment.</p>'+c.materials.map(m=>'<div class="listrow"><div class="row"><span class="fileicon">'+esc(m.filename.split('.').pop().toUpperCase())+'</span><strong>'+esc(m.filename)+'</strong></div><a href="/api/materials/'+m.id+'/download">Download ↓</a></div>').join('')+'</div>'+
  '<div class="panel"><h2>Assessments</h2>'+ (c.quizzes.map(q=>'<div class="listrow"><div><strong>'+esc(q.title)+'</strong><div class="muted">'+q.question_count+' questions · '+q.duration+' minutes'+(q.best_score!==null?' · Best: '+q.best_score+'/'+q.question_count:'')+'</div></div>'+btn('Start / resume quiz','startAttempt('+q.id+','+id+')','small')+'</div>').join('')||'<p class="muted">No published quizzes yet.</p>')+'</div>');
});
const startAttempt=task(async(qid,cid)=>{
  if(!confirm('Start or resume this timed quiz? The timer continues even if you leave the page.'))return;
  const a=await api('/student/quizzes/'+qid+'/start',json('POST'));
  activeAttempt=a;activeAttempt.courseId=cid;selected={};
  try{selected=JSON.parse(sessionStorage.getItem('learnx-answers-'+a.id)||'{}')}catch{}
  renderAttempt();
});
function renderAttempt(){
  clearInterval(timer);const a=activeAttempt;
  const deadline=Date.now()+Math.max(0,a.expires_at-a.server_time)*1000;
  shell('My learning',heading('Timed assessment','Select one answer per question. Your submission is validated by the server.','<span id="clock" class="timer">--:--</span>')+
    '<div class="panel"><div class="row between"><h2>Quiz progress</h2><strong id="answered"></strong></div><div class="progressbar"><i id="attemptProgress"></i></div></div>'+
    '<form id="attemptForm">'+a.questions.map((q,i)=>'<div class="panel"><h3>'+(i+1)+'. '+esc(q.question)+'</h3>'+q.options.map(o=>'<label class="choice"><input type="radio" name="'+esc(q.id)+'" value="'+esc(o.id)+'" '+(selected[q.id]===o.id?'checked':'')+'>'+esc(o.text)+'</label>').join('')+'</div>').join('')+'<button class="btn" type="submit">Submit assessment</button></form>');
  const form=document.getElementById('attemptForm');
  function update(){
    selected=dataForm(form);try{sessionStorage.setItem('learnx-answers-'+a.id,JSON.stringify(selected))}catch{}
    document.getElementById('answered').textContent=Object.keys(selected).length+' / '+a.questions.length+' answered';
    document.getElementById('attemptProgress').style.width=(Object.keys(selected).length/a.questions.length*100)+'%';
  }
  form.addEventListener('change',update);update();
  bind('attemptForm',async()=>{if(confirm('Submit your answers now?'))await finishAttempt()});
  const tick=()=>{
    const clock=document.getElementById('clock');if(!clock){clearInterval(timer);return}
    const secs=Math.max(0,Math.ceil((deadline-Date.now())/1000));
    clock.textContent=String(Math.floor(secs/60)).padStart(2,'0')+':'+String(secs%60).padStart(2,'0');
    clock.classList.toggle('late',secs<=30);
    if(secs<=2){clearInterval(timer);finishAttempt().catch(e=>toast(e.message,true))}
  };
  timer=setInterval(tick,250);tick();
}
let submitting=false;
async function finishAttempt(){
  if(submitting)return;submitting=true;
  try{
    const a=activeAttempt, result=await api('/student/attempts/'+a.id+'/submit',json('POST',{answers:selected}));
    clearInterval(timer);try{sessionStorage.removeItem('learnx-answers-'+a.id)}catch{}
    const pct=Math.round(result.score/result.total*100);
    shell('My learning','<div class="panel score"><h1>'+ (result.expired?'Time expired':'Assessment complete!')+'</h1><p class="desc">'+(result.expired?'Your submission reached the server after the deadline.':'Your score has been calculated and saved by the server.')+'</p><div class="score-num">'+pct+'%</div><h2>'+result.score+' / '+result.total+' correct</h2><div class="row wrap" style="justify-content:center;margin-top:25px">'+btn('Back to course','learnCourse('+a.courseId+')','secondary')+btn('View progress','showProgress()')+'</div></div>');
  }finally{submitting=false}
}
const showProgress=task(async()=>{
  clearInterval(timer);const p=await api('/student/progress');
  const avg=p.length?Math.round(p.reduce((s,r)=>s+r.score/r.total*100,0)/p.length):0;
  shell('Progress',heading('Your progress','Your completed assessments and server-validated results.')+'<div class="stats">'+stat('Attempts',p.length)+stat('Average',avg+'%')+stat('Best score',p.length?Math.max(...p.map(r=>Math.round(r.score/r.total*100)))+'%':'—')+stat('Timed out',p.filter(r=>r.expired).length)+'</div><div class="panel"><h2>Assessment history</h2>'+ (p.map(r=>'<div class="listrow"><div style="flex:1;min-width:150px"><strong>'+esc(r.quiz)+'</strong><div class="muted">'+esc(r.course)+' · '+new Date(r.submitted_at*1000).toLocaleDateString()+'</div></div><div style="min-width:100px"><div class="progressbar"><i style="width:'+Math.round(r.score/r.total*100)+'%"></i></div></div><strong>'+r.score+'/'+r.total+'</strong>'+badge(r.expired?'Expired':'Completed',r.expired?'':'ok')+'</div>').join('')||'<p class="muted">No completed quizzes yet.</p>')+'</div>');
});
(async()=>{try{user=await api('/me');await home()}catch{renderAuth()}})();
