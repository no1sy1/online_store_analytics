// функция прокрутки таблицы
function scrollToTop() {
    const tableContainer = document.querySelector('.table-responsive');
    if (tableContainer) {
        tableContainer.scrollTop = 0;
    }
}

// функция для очистки поиска
function clearSearch() {
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        searchInput.value = '';
        searchInput.dispatchEvent(new Event('input'));
    }
}
