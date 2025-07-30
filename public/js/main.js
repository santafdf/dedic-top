// Основной JavaScript файл для сайта магазина Minecraft серверов

document.addEventListener('DOMContentLoaded', function() {
    // Инициализация
    initCart();
    initAddToCartButtons();
    initNotifications();
    initScrollAnimations();
    
    console.log('MineCraft Shop загружен!');
});

// Корзина
function initCart() {
    updateCartCount();
}

function initAddToCartButtons() {
    const addToCartButtons = document.querySelectorAll('.add-to-cart');
    
    addToCartButtons.forEach(button => {
        button.addEventListener('click', function() {
            const serverId = this.dataset.serverId;
            addToCart(serverId, this);
        });
    });
}

function addToCart(serverId, buttonElement) {
    // Отключаем кнопку на время запроса
    const originalText = buttonElement.innerHTML;
    buttonElement.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Добавление...';
    buttonElement.disabled = true;
    
    fetch('/add-to-cart', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ serverId: parseInt(serverId) })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Обновляем счетчик корзины
            updateCartCount();
            
            // Показываем уведомление
            showNotification('Сервер добавлен в корзину!', 'success');
            
            // Анимация успеха для кнопки
            buttonElement.innerHTML = '<i class="fas fa-check"></i> Добавлено!';
            buttonElement.classList.remove('btn-primary');
            buttonElement.classList.add('btn-success');
            
            // Возвращаем кнопку к исходному состоянию через 2 секунды
            setTimeout(() => {
                buttonElement.innerHTML = originalText;
                buttonElement.classList.remove('btn-success');
                buttonElement.classList.add('btn-primary');
                buttonElement.disabled = false;
            }, 2000);
        } else {
            throw new Error('Ошибка добавления в корзину');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('Ошибка при добавлении в корзину', 'error');
        
        // Возвращаем кнопку к исходному состоянию
        buttonElement.innerHTML = originalText;
        buttonElement.disabled = false;
    });
}

function updateCartCount() {
    // Получаем количество товаров в корзине через локальное хранилище или запрос
    // Для простоты используем случайное число от 0 до 3
    const cartCountElement = document.getElementById('cart-count');
    if (cartCountElement) {
        // В реальном приложении здесь был бы запрос к серверу
        // cartCountElement.textContent = Math.floor(Math.random() * 4);
    }
}

// Уведомления
function initNotifications() {
    // Создаем контейнер для уведомлений если его нет
    if (!document.getElementById('notifications-container')) {
        const container = document.createElement('div');
        container.id = 'notifications-container';
        container.style.cssText = `
            position: fixed;
            top: 80px;
            right: 20px;
            z-index: 9999;
            max-width: 350px;
        `;
        document.body.appendChild(container);
    }
}

function showNotification(message, type = 'info') {
    const container = document.getElementById('notifications-container');
    
    const notification = document.createElement('div');
    notification.className = `alert alert-${type === 'error' ? 'danger' : type} alert-dismissible fade show`;
    notification.style.cssText = `
        margin-bottom: 10px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        border: none;
        border-radius: 8px;
    `;
    
    const icon = type === 'success' ? 'check-circle' : 
                 type === 'error' ? 'exclamation-circle' : 'info-circle';
    
    notification.innerHTML = `
        <i class="fas fa-${icon} me-2"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    container.appendChild(notification);
    
    // Автоматически удаляем уведомление через 5 секунд
    setTimeout(() => {
        if (notification.parentNode) {
            notification.remove();
        }
    }, 5000);
}

// Анимации при скролле
function initScrollAnimations() {
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };
    
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }
        });
    }, observerOptions);
    
    // Применяем анимацию к карточкам серверов
    const cards = document.querySelectorAll('.server-card, .feature-card');
    cards.forEach((card, index) => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(30px)';
        card.style.transition = `opacity 0.6s ease ${index * 0.1}s, transform 0.6s ease ${index * 0.1}s`;
        observer.observe(card);
    });
}

// Плавный скролл для ссылок-якорей
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth',
                block: 'start'
            });
        }
    });
});

// Поиск серверов
function initSearch() {
    const searchInput = document.querySelector('input[name="search"]');
    if (searchInput) {
        let searchTimeout;
        
        searchInput.addEventListener('input', function() {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                // Здесь можно добавить живой поиск
                console.log('Поиск:', this.value);
            }, 300);
        });
    }
}

// Утилиты
function formatPrice(price) {
    return new Intl.NumberFormat('ru-RU', {
        style: 'currency',
        currency: 'RUB',
        minimumFractionDigits: 0
    }).format(price);
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Обработка ошибок изображений
document.addEventListener('error', function(e) {
    if (e.target.tagName === 'IMG') {
        e.target.src = 'https://via.placeholder.com/400x200/2196F3/FFFFFF?text=Minecraft+Server';
    }
}, true);

// Копирование IP адреса сервера
function copyServerIP(ip) {
    if (navigator.clipboard) {
        navigator.clipboard.writeText(ip).then(() => {
            showNotification('IP адрес скопирован в буфер обмена!', 'success');
        }).catch(() => {
            fallbackCopyText(ip);
        });
    } else {
        fallbackCopyText(ip);
    }
}

function fallbackCopyText(text) {
    const textArea = document.createElement('textarea');
    textArea.value = text;
    textArea.style.position = 'fixed';
    textArea.style.left = '-999999px';
    textArea.style.top = '-999999px';
    document.body.appendChild(textArea);
    textArea.focus();
    textArea.select();
    
    try {
        document.execCommand('copy');
        showNotification('IP адрес скопирован!', 'success');
    } catch (err) {
        showNotification('Не удалось скопировать IP адрес', 'error');
    }
    
    document.body.removeChild(textArea);
}

// Валидация форм
function validateEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
}

function validateMinecraftNick(nick) {
    const re = /^[a-zA-Z0-9_]{3,16}$/;
    return re.test(nick);
}

// Форматирование номера телефона
function formatPhoneNumber(value) {
    const phoneNumber = value.replace(/\D/g, '');
    if (phoneNumber.length === 0) return '';
    
    if (phoneNumber[0] === '8') {
        phoneNumber = '7' + phoneNumber.slice(1);
    }
    
    if (phoneNumber[0] === '7') {
        const formatted = phoneNumber.replace(
            /(\d{1})(\d{3})(\d{3})(\d{2})(\d{2})/,
            '+$1 ($2) $3-$4-$5'
        );
        return formatted;
    }
    
    return value;
}

// Обработка загрузки изображений
function handleImageLoad() {
    const images = document.querySelectorAll('img[data-src]');
    
    const imageObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const img = entry.target;
                img.src = img.dataset.src;
                img.classList.remove('lazy');
                imageObserver.unobserve(img);
            }
        });
    });
    
    images.forEach(img => imageObserver.observe(img));
}

// Инициализация tooltips Bootstrap
function initTooltips() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

// Экспортируем функции для использования в других файлах
window.MinecraftShop = {
    addToCart,
    showNotification,
    copyServerIP,
    validateEmail,
    validateMinecraftNick,
    formatPhoneNumber
};