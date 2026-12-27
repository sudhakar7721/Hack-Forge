import React, { useEffect, useState } from 'react';
import AppContext from './context/AppContext';
import { API, api } from './api';
import { emptyStudent } from './constants';
import CustomScrollbar from './components/CustomScrollbar';
import { MaatramMotionProvider, MaatramPointerEngine, MaatramScrollProgress } from './components/motion';
import LoginPage from './pages/LoginPage';
import WorkspacePage from './pages/WorkspacePage';

function App(){
 const [user,setUser]=useState(null),[username,setUsername]=useState(''),[password,setPassword]=useState(''),[showForgot,setShowForgot]=useState(false),[showRegister,setShowRegister]=useState(false),[showGoogle,setShowGoogle]=useState(false),[googleEmail,setGoogleEmail]=useState(''),[googlePassword,setGooglePassword]=useState(''),[googleConfigured,setGoogleConfigured]=useState(null),[registerForm,setRegisterForm]=useState({full_name:'',username:'',email:'',phone:'',password:'',confirm_password:''}),[phone,setPhone]=useState(''),[otp,setOtp]=useState(''),[newPassword,setNewPassword]=useState(''),[forgotUser,setForgotUser]=useState(''),[otpReady,setOtpReady]=useState(false);
 const [page,setPage]=useState('Dashboard'),[students,setStudents]=useState([]),[alumni,setAlumni]=useState([]),[stats,setStats]=useState({}),[notifications,setNotifications]=useState([]),[showAlumniWelcome,setShowAlumniWelcome]=useState(false),[query,setQuery]=useState(''),[selected,setSelected]=useState(null),[form,setForm]=useState(emptyStudent),[modal,setModal]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState(''),[mobileNav,setMobileNav]=useState(false),[volunteerType,setVolunteerType]=useState('');
 const [alumniProjects,setAlumniProjects]=useState([]),[alumniAvailability,setAlumniAvailability]=useState([]),[projectForm,setProjectForm]=useState({project_type:'Palm Tree Plantation',title:'',activity_date:'',activity_time:'',place:'',latitude:'',longitude:'',details:'',participant_count:'',photo_data:'',photo_name:''}),[availabilityForm,setAvailabilityForm]=useState({skill_area:'',available_for:'',availability_status:'Available',available_from:'',contact_email:'',contact_phone:'',notes:''});
 const [infos,setInfos]=useState([]),[feedback,setFeedback]=useState([]),[infoForm,setInfoForm]=useState({zone_name:'',sender_role:'Zone Incharge',title:'',message:'',link:'',attachment_name:'',attachment_data:''}),[feedbackText,setFeedbackText]=useState(''),[assignId,setAssignId]=useState(''),[assignForm,setAssignForm]=useState({zone_name:'',zone_incharge:'',college:'',department:'',anchor_name:'',mentor_name:'',spoc_name:''}),[subjectForm,setSubjectForm]=useState({semester:'',subject_name:'',marks:''}),[zoneFilter,setZoneFilter]=useState('');
 async function load(){try{const [s,a,st,nn]=await Promise.all([api('/students'),api('/alumni'),api('/dashboard/'+user.role),api('/notifications')]);setStudents(s);setAlumni(a);setStats(st);setNotifications(nn);if(user.role==='alumni'&&nn.some(n=>n.notification_type==='alumni_conversion'&&!n.read_at))setShowAlumniWelcome(true);const mine=s.find(x=>x.user_id===user.id)||s.find(x=>x.full_name===user.display_name);const zone=mine?.zone_name||mine?.zone_incharge||(user.role==='alumni'?zoneFilter:'');const [ii,ff,pp,aa]=await Promise.all([api('/informations'+(zone?'?zone='+encodeURIComponent(zone):'')),api('/feedback'+(zone?'?zone='+encodeURIComponent(zone):'')),api('/alumni/projects'),api('/alumni/availability')]);setInfos(ii);setFeedback(ff);setAlumniProjects(pp);setAlumniAvailability(aa)}catch(e){setError(e.message+' — check the FastAPI backend.')}}
 useEffect(()=>{if(user)load()},[user]);
 useEffect(()=>{
   let active=true;
   async function restoreSession(){
     const params=new URLSearchParams(window.location.search);
     const authErr=params.get('auth_error');
     if(authErr){
       const messages={
         unregistered:'This Google email is not registered with MAATRAM. Sign in with your username and password or contact an administrator.',
         unverified:'Your Google email must be verified before signing in.',
         inactive:'This account is deactivated. Contact an administrator.',
         cancelled:'Google sign-in was cancelled.',
       };
       if(active)setError(messages[authErr]||'Unable to complete Google sign-in.');
       params.delete('auth_error');
       const clean=window.location.pathname+(params.toString()?'?'+params.toString():'');
       window.history.replaceState({},'',clean);
     }
     if(window.localStorage.getItem('maatram_access_token')){
       try{
         const current=await api('/auth/session');
         if(active){setUser(current);setPage('Dashboard')}
         return;
       }catch{window.localStorage.removeItem('maatram_access_token')}
     }
     for(const endpoint of ['/auth/google/session','/auth/github/session']){
       try{
         const response=await fetch(API+endpoint,{credentials:'include'});
         const account=response.ok?await response.json():null;
         if(active&&account){if(account.access_token)window.localStorage.setItem('maatram_access_token',account.access_token);setUser(account);setPage('Dashboard');return}
       }catch{}
     }
   }
   restoreSession();
   return ()=>{active=false};
 },[]);
 const menu= user?.role==='student'?['Dashboard','My Details','My Lifecycle','Academics','Volunteering','Mentorship','Smart Directory','Informations','Feedback','Notifications','Course Completion']:user?.role==='alumni'?['Dashboard','Alumni Onboarding','My Alumni Profile','Career Profile','Alumni Association Membership','Alumni Association','Alumni Connect','Student Directory','Mentorship','Assign Students','Alumni Community','Volunteering','Alumni Projects','Special Teams','Smart Directory','My Lifecycle','Zone Dashboard','Informations','Feedback','Notifications']:user?.role==='admin'?['Dashboard','Applications & Admissions','Students','Student Directory','Unified Lifecycle','Alumni Conversions','Alumni','Alumni Career Profiles','Alumni Memberships','Alumni Association Management','Mentorship Management','Career Growth Management','Alumni Volunteering','Community Moderation','Special Teams Management','Smart Directory','Zone Dashboard','College Zone Allocation','Assign Students','Informations','Feedback','Reports','System Control Center']:['Dashboard','Students','Unified Lifecycle','Smart Directory','Alumni','Mentorship Management','Career Growth Management','Alumni Volunteering','Volunteering','Community Moderation','Special Teams Management','Zone Dashboard','Informations','Feedback','Activities','Event Log'];
 async function saveStudentField(field,value){if(!myStudent)return;try{const payload={...emptyStudent,...myStudent,[field]:value};for(const k of ['age','tenth_mark','tenth_percentage','twelfth_mark','twelfth_percentage'])payload[k]=payload[k]===''||payload[k]==null?null:Number(payload[k]);await api('/students/'+myStudent.id,{method:'PUT',body:JSON.stringify(payload)});setMessage('Profile updated');await load()}catch(err){setError(err.message)}}
 async function signIn(e){e.preventDefault();setError('');setBusy(true);try{const u=await api('/auth/login',{method:'POST',body:JSON.stringify({username,password})});setPassword('');setUser(u);setPage('Dashboard');setMessage('Welcome back, '+u.display_name)}catch(e){setError(e.message)}finally{setBusy(false)}}
 async function register(e){e.preventDefault();setError('');if(registerForm.password!==registerForm.confirm_password){setError('Passwords do not match.');return}setBusy(true);try{const u=await api('/auth/register',{method:'POST',body:JSON.stringify({full_name:registerForm.full_name,username:registerForm.username,email:registerForm.email,phone:registerForm.phone,password:registerForm.password})});setUser(u);setPage('Dashboard');setShowRegister(false);setRegisterForm({full_name:'',username:'',email:'',phone:'',password:'',confirm_password:''});setMessage('Account created successfully. Welcome, '+u.display_name)}catch(e){setError(e.message)}finally{setBusy(false)}}
 async function signInWithEmailPassword(e){
   e.preventDefault();
   setError('');
   setMessage('');
   setBusy(true);
   try{
     const u=await api('/auth/login',{method:'POST',body:JSON.stringify({username:googleEmail.trim().toLowerCase(),password:googlePassword})});
     setGooglePassword('');
     setShowGoogle(false);
     setUser(u);
     setPage('Dashboard');
     setMessage('Welcome back, '+u.display_name);
   }catch(err){
     setError(err.message);
   }finally{
     setBusy(false);
   }
 }
 async function signInWithGoogle(emailHint=''){
   setError('');
   setMessage('');
   try{
     const status=await api('/auth/google/status');
     setGoogleConfigured(Boolean(status?.configured));
     if(status?.configured){
       const q=emailHint.trim()?'?login_hint='+encodeURIComponent(emailHint.trim().toLowerCase()):'';
       window.location.assign(API+'/auth/google/login'+q);
       return;
     }
   }catch(e){
     setGoogleConfigured(false);
   }
   if(emailHint.trim())setGoogleEmail(emailHint.trim());
   setShowGoogle(true);
 }
 function signInWithGithub(){window.location.assign(API+'/auth/github/login')}
 async function signOut(){const tok=window.localStorage.getItem('maatram_access_token');try{await fetch(API+'/auth/logout',{method:'POST',credentials:'include',headers:tok?{Authorization:'Bearer '+tok}:{}})}catch{}window.localStorage.removeItem('maatram_access_token');setPassword('');setOtp('');setNewPassword('');setUser(null);setNotifications([]);setShowAlumniWelcome(false);setMessage('');setError('');setPage('Dashboard')}
 async function markNotificationRead(id){try{await api('/notifications/'+id+'/read',{method:'POST'});setNotifications(items=>items.map(item=>item.id===id?{...item,read_at:new Date().toISOString()}:item))}catch(e){setError(e.message)}}
 async function markAllNotificationsRead(){try{await api('/notifications/read-all',{method:'POST'});const now=new Date().toISOString();setNotifications(items=>items.map(item=>item.read_at?item:{...item,read_at:now}));setMessage('All notifications marked as read')}catch(e){setError(e.message)}}
 async function sendOtp(e){e.preventDefault();try{const r=await api('/auth/forgot-password',{method:'POST',body:JSON.stringify({phone})});setOtpReady(true);setMessage(r.demo_otp?'Local test OTP: '+r.demo_otp+' (SMS is not configured)':r.message)}catch(e){setError(e.message)}}
 async function reset(e){e.preventDefault();try{const r=await api('/auth/reset-password',{method:'POST',body:JSON.stringify({username:forgotUser,phone,otp,new_password:newPassword})});setOtp('');setNewPassword('');setMessage(r.message);setShowForgot(false);setOtpReady(false)}catch(e){setError(e.message)}}
 async function saveStudent(e){e.preventDefault();setBusy(true);try{const payload={...form,age:form.age?Number(form.age):null,tenth_mark:form.tenth_mark?Number(form.tenth_mark):null,tenth_percentage:form.tenth_percentage?Number(form.tenth_percentage):null,twelfth_mark:form.twelfth_mark?Number(form.twelfth_mark):null,twelfth_percentage:form.twelfth_percentage?Number(form.twelfth_percentage):null};if(selected)await api('/students/'+selected.id,{method:'PUT',body:JSON.stringify(payload)});else await api('/students',{method:'POST',body:JSON.stringify(payload)});setModal(false);setSelected(null);setForm(emptyStudent);setMessage('Student record saved');await load()}catch(e){setError(e.message)}finally{setBusy(false)}}
 const myStudent=students.find(s=>s.user_id===user?.id)||students.find(s=>s.full_name===user?.display_name);
 const filtered=students.filter(s=>((s.full_name||'')+' '+(s.application_number||'')+' '+(s.email||'')+' '+(s.registration_number||'')+' '+(s.college||'')+' '+(s.department||'')).toLowerCase().includes(query.toLowerCase()));
 const zoneStudents=user?.role==='alumni'&&zoneFilter?filtered.filter(s=>(s.zone_name||s.zone_incharge)===zoneFilter):filtered;

 const appState = {
  API,
  api,
  emptyStudent,
  user,
  setUser,
  username,
  setUsername,
  password,
  setPassword,
  showForgot,
  setShowForgot,
  showRegister,
  setShowRegister,
  showGoogle,
  setShowGoogle,
  googleEmail,
  setGoogleEmail,
  googlePassword,
  setGooglePassword,
  googleConfigured,
  registerForm,
  setRegisterForm,
  phone,
  setPhone,
  otp,
  setOtp,
  newPassword,
  setNewPassword,
  forgotUser,
  setForgotUser,
  otpReady,
  setOtpReady,
  page,
  setPage,
  students,
  setStudents,
  alumni,
  setAlumni,
  stats,
  setStats,
  notifications,
  setNotifications,
  showAlumniWelcome,
  setShowAlumniWelcome,
  markNotificationRead,
  markAllNotificationsRead,
  query,
  setQuery,
  selected,
  setSelected,
  form,
  setForm,
  modal,
  setModal,
  busy,
  setBusy,
  message,
  setMessage,
  error,
  setError,
  mobileNav,
  setMobileNav,
  volunteerType,
  setVolunteerType,
  alumniProjects,
  setAlumniProjects,
  alumniAvailability,
  setAlumniAvailability,
  projectForm,
  setProjectForm,
  availabilityForm,
  setAvailabilityForm,
  infos,
  setInfos,
  feedback,
  setFeedback,
  infoForm,
  setInfoForm,
  feedbackText,
  setFeedbackText,
  assignId,
  setAssignId,
  assignForm,
  setAssignForm,
  subjectForm,
  setSubjectForm,
  zoneFilter,
  setZoneFilter,
  menu,
  load,
  saveStudentField,
  signIn,
  register,
  signInWithEmailPassword,
  signInWithGoogle,
  signInWithGithub,
  signOut,
  sendOtp,
  reset,
  saveStudent,
  myStudent,
  filtered,
  zoneStudents
 };
 return (
  <MaatramMotionProvider>
   <AppContext.Provider value={appState}>
    <MaatramPointerEngine/>
    <MaatramScrollProgress/>
    <CustomScrollbar/>
    {user ? <WorkspacePage/> : <LoginPage/>}
   </AppContext.Provider>
  </MaatramMotionProvider>
 );
}

export default App;
