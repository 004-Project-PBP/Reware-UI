document.addEventListener('submit', async(event) => {
    const form = event.target.closest('.brand-panel form');
    if (!form) return;
    event.preventDefault();

    const response = await fetch(form.action, { method : 'POST', body: new FormData(form)});
    const page = new DOMParser().parseFromString(await response.text(), 'text/html');
    document.querySelector('.brand-panel').replaceWith(page.querySelector('.brand-panel'));
});