// Public donor information. Campaign management lives in the protected portal.
(() => {
 const find = s => document.querySelector(s);
 const home = location.protocol==='file:' ? '../../../../AI-DEMO.html' : '/';
 find('#donor-home').href=home;
 find('#back').href=home;
 if(document.referrer && location.protocol!=='file:' && new URL(document.referrer).origin===location.origin) find('#back').href=document.referrer;
 find('#stage').innerHTML=`<article><small>GIVING THROUGH CAREGRID</small><h2>How to support an NGO</h2>
 <ol><li>1. Sign in as a sponsor and open Donations.</li><li>2. Choose a registered NGO and the cause you want to support.</li><li>3. Check the recipient and amount before confirming in the official checkout.</li></ol>
 <p>Never share card details or a verification code in chat.</p></article>
 <article><h2>Donor questions</h2><div class="line"><button>How can I donate?</button><button lang="ur">عطیہ کیسے دیں؟</button></div>
 <form><label>Question<textarea dir="auto" required maxlength="220" placeholder="Ask about donations"></textarea></label>
 <button class="primary">Ask CareGrid</button></form><aside dir="auto" id="answer" role="status">Choose a question or type your own.</aside></article>`;
 const input=find('textarea');
 let stopped=false;
 function answer(){
  const q=input.value.trim().toLowerCase().replace(/[?؟.!]+$/,'');
  if(!q)return;
  if(['stop','unsubscribe','بند کریں'].includes(q))stopped=true;
  find('#answer').textContent=stopped?'Opted out. No further replies.':
   q==='عطیہ کیسے دیں'?'اسپانسر اکاؤنٹ میں عطیات کھولیں، تنظیم منتخب کریں اور رقم کی تصدیق کریں۔':
   ['donate','how can i donate'].includes(q)?'Open Sponsor → Donations. Select your NGO, choose a cause and review the amount.':
   ['thank you','thanks','شکریہ'].includes(q)?'Thank you for supporting the community.':'Please contact the NGO directly for help with that question.';
 }
 for(const btn of document.querySelectorAll('.line button'))btn.onclick=()=>{input.value=btn.textContent;answer()};
 find('form').onsubmit=e=>{e.preventDefault();answer()};
})();
