const devices = document.querySelector('select[name=id]');
devices.addEventListener('change', () => devices.form.requestSubmit());
for (const form of document.querySelectorAll('.ack')) {
    form.addEventListener('submit', e => {
        if (!confirm('确认已接手处理此告警？同步后设备将停止持续提醒，云端会清除该告警的现场更新。')) e.preventDefault();
    });
}
const enabled = document.querySelector('[name=enabled]');
if (enabled) {
    const update = () => {
        for (const field of document.querySelectorAll('input[type=number]')) {
            field.disabled = !enabled.checked;
            field.required = enabled.checked;
        }
    };
    enabled.addEventListener('change', update);
    update();
}

if (document.querySelector('.metrics')) {
    setInterval(() => {
        if (!document.hidden && !document.querySelector('details[open]') &&
            document.activeElement === document.body) location.reload();
    }, 30000);
}
