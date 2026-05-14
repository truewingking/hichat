// 主 JavaScript 文件

document.addEventListener('DOMContentLoaded', function() {
    // 自動隱藏警報消息
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(function(alert) {
        setTimeout(function() {
            alert.style.opacity = '0';
            alert.style.transition = 'opacity 0.5s';
            setTimeout(function() {
                alert.remove();
            }, 500);
        }, 5000);
    });

    // 確認刪除操作
    const deleteForms = document.querySelectorAll('form[onsubmit*="confirm"]');
    deleteForms.forEach(function(form) {
        form.addEventListener('submit', function(e) {
            if (!confirm('確定要執行此操作嗎？')) {
                e.preventDefault();
            }
        });
    });

    // 表單驗證
    const forms = document.querySelectorAll('.form');
    forms.forEach(function(form) {
        form.addEventListener('submit', function(e) {
            const requiredFields = form.querySelectorAll('[required]');
            let isValid = true;
            
            requiredFields.forEach(function(field) {
                if (!field.value.trim()) {
                    isValid = false;
                    field.style.borderColor = '#e74c3c';
                } else {
                    field.style.borderColor = '#ddd';
                }
            });
            
            if (!isValid) {
                e.preventDefault();
                alert('請填寫所有必填字段');
            }
        });
    });

    // 多選下拉框提示
    const multiSelects = document.querySelectorAll('select[multiple]');
    multiSelects.forEach(function(select) {
        select.addEventListener('click', function() {
            if (!navigator.userAgent.includes('Mac')) {
                console.log('按住 Ctrl 鍵可多選');
            }
        });
    });
});

// 自定義 shuffle 過濾器（用於 Jinja2 模板）
// 注意：這需要在 Flask 應用中註冊過濾器
// app.jinja_env.filters['shuffle'] = lambda x: random.sample(x, len(x))
