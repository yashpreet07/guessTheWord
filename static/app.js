function renderRow(word,result){
  const row = document.createElement('div');
  for(let i=0;i<5;i++){
    const t = document.createElement('div');
    t.className='tile';
    t.textContent = word[i];
    if(result){
      if(result[i]==='G') t.classList.add('green');
      else if(result[i]==='O') t.classList.add('orange');
      else t.classList.add('grey');
    }
    row.appendChild(t);
  }
  return row;
}

function renderBoardFromPast(){
  const board = document.getElementById('board');
  board.innerHTML = '';
  if(typeof PAST_GUESSES !== 'undefined'){
    PAST_GUESSES.forEach(g=>{
      board.appendChild(renderRow(g.word,g.result));
    });
  }
}

if(typeof GAME_ID !== 'undefined'){
  renderBoardFromPast();
  document.getElementById('submitGuess').addEventListener('click',async()=>{
    const inEl = document.getElementById('guessInput');
    const guess = inEl.value.trim().toUpperCase();
    if(guess.length!==5 || /[^A-Z]/.test(guess)){
      alert('Enter 5 uppercase letters only');
      return;
    }
    const resp = await fetch('/api/guess',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({game_id:GAME_ID,guess:guess})});
    const j = await resp.json();
    if(!resp.ok){ alert(j.error||JSON.stringify(j)); return; }
    PAST_GUESSES.push({word:guess,result:j.result});
    renderBoardFromPast();
    // reset input for next attempt
    inEl.value = '';
    inEl.placeholder = 'ENTER 5 UPPERCASE';
    inEl.focus();
    if(j.won){ alert('Congratulations! You guessed the word.'); location.href='/dashboard'; }
    else if(j.attempt_no>=5){ alert('Better luck next time!'); location.href='/dashboard'; }
  });
}

const dayForm = document.getElementById('dayReportForm');
if(dayForm){
  dayForm.addEventListener('submit',async(e)=>{
    e.preventDefault();
    const d = document.getElementById('rdate').value.trim();
    const r = await fetch('/admin/report/day?date='+encodeURIComponent(d));
    const j = await r.json();
    document.getElementById('dayReport').textContent = JSON.stringify(j,null,2);
  });
}
const userForm = document.getElementById('userReportForm');
if(userForm){
  userForm.addEventListener('submit',async(e)=>{
    e.preventDefault();
    const u = document.getElementById('ruser').value.trim();
    const r = await fetch('/admin/report/user?username='+encodeURIComponent(u));
    const j = await r.json();
    document.getElementById('userReport').textContent = JSON.stringify(j,null,2);
  });
}
