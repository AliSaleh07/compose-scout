try {
  var t = localStorage.getItem('theme'), f = localStorage.getItem('font');
  if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t;
  if (f) document.documentElement.style.fontSize = f + '%';
} catch (e) {}
