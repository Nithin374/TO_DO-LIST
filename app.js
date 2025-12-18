const form = document.getElementById('login-form');
const card = document.getElementById('login-card');
const btn = document.getElementById('login-btn');

form.addEventListener('submit', (e) => {
  e.preventDefault();
  const email = form.email.value.trim();
  const pass = form.password.value;


  if (!email || !pass || pass.length < 4) {
    // invalid: shake card
    card.style.animation = 'shake .45s ease';
    setTimeout(() => card.style.animation = '', 500);
    btn.textContent = 'Try again';
    setTimeout(() => btn.textContent = 'Sign in', 900);
    return;
  }

  // success animation: button to loading, then success
  btn.disabled = true;
  const original = btn.innerHTML;
  btn.innerHTML = 'Signing...';
  btn.classList.add('loading');

  setTimeout(() => {
    btn.innerHTML = 'Welcome';
    btn.classList.remove('loading');
    btn.style.transform = 'scale(1.02)';
    card.style.transition = 'transform .45s ease, opacity .45s ease';
    card.style.transform = 'translateY(-8px) scale(1.01)';

    // simulate redirect
    setTimeout(() => {
      btn.innerHTML = original;
      btn.disabled = false;
      card.style.transform = '';
    }, 900);
  }, 1100);
});

// floating label support: remove placeholder-shown issues on page load
window.addEventListener('load', () => {
  document.querySelectorAll('.field input').forEach(inp => {
    // ensure :placeholder-shown works: set placeholder to a single space
    if (!inp.placeholder) inp.placeholder = ' ';
  });
});
