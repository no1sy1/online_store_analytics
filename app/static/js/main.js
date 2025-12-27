// фунция лдя отображения формы входа
function showLoginForm() {
    const overlay = document.getElementById('overlay');
    const modal = document.getElementById('loginFormContainer');
    const header = document.querySelector('header');
    
    overlay.style.display = 'block';
    modal.style.display = 'block';
    
    overlay.style.background = 'rgba(0, 0, 0, 0.3)';
    overlay.style.backdropFilter = 'blur(5px)';
    overlay.style.webkitBackdropFilter = 'blur(5px)';
    
    header.style.filter = 'blur(5px)';
    header.style.opacity = '0.7';
    
    document.body.style.overflow = 'hidden';
}

// функция для скрытия формы
function hideLoginForm() {
    const overlay = document.getElementById('overlay');
    const modal = document.getElementById('loginFormContainer');
    const header = document.querySelector('header');
    
    overlay.style.display = 'none';
    modal.style.display = 'none';
    
    header.style.filter = 'none';
    header.style.opacity = '1';
    
    document.body.style.overflow = 'auto';
}

// функция для отображения формы регистрации 
function showRegisterForm() {
    alert('Регистрация временно отключена. Используйте тестовый аккаунт.');
}

// функция валидации формы входа перед отправкой
function validateLogin() {
    const form = document.getElementById('realLoginForm');
    console.log('Отправка формы входа на URL:', form.action);
    console.log('Метод:', form.method);
    
    const formData = new FormData(form);
    for (let [key, value] of formData.entries()) {
        console.log(key + ': ' + value);
    }
    
    return true;
}

// закрытие формы, если нажать на пустую область
document.getElementById('overlay').addEventListener('click', hideLoginForm);

// закрытие формы, если нажать клавишу ESC
document.addEventListener('keydown', function(event) {
    if (event.key === 'Escape' && document.getElementById('loginFormContainer').style.display === 'block') {
        hideLoginForm();
    }
});