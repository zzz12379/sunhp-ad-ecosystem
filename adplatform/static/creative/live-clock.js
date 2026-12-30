(function () {
  const formatter = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    weekday: 'long',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23'
  });

  function updateClock() {
    const parts = {};
    formatter.formatToParts(new Date()).forEach(function (part) {
      if (part.type !== 'literal') parts[part.type] = part.value;
    });

    const date = parts.year + '年' + parts.month + '月' + parts.day + '日';
    const weekday = parts.weekday || '';
    const time = parts.hour + ':' + parts.minute + ':' + parts.second;

    document.querySelectorAll('[data-live-clock="full"]').forEach(function (el) {
      el.textContent = date + ' · ' + weekday + ' · ' + time;
    });
    document.querySelectorAll('[data-live-clock="date"]').forEach(function (el) {
      el.textContent = date + ' · ' + weekday;
    });
    document.querySelectorAll('[data-live-clock="time"]').forEach(function (el) {
      el.textContent = time;
    });
  }

  updateClock();
  window.setInterval(updateClock, 1000);
})();