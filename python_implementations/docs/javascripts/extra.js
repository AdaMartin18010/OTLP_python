// 自定义JavaScript

// 代码复制提示
document$.subscribe(function() {
  // 平滑滚动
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

  // 代码块复制成功提示
  document.querySelectorAll('.md-clipboard').forEach(button => {
    button.addEventListener('click', function() {
      const tooltip = this.querySelector('.md-clipboard__message');
      if (tooltip) {
        setTimeout(() => {
          tooltip.textContent = '已复制!';
        }, 100);
      }
    });
  });
});

// 页面加载完成后的初始化
window.addEventListener('DOMContentLoaded', (event) => {
  console.log('OTLP Python Docs loaded successfully!');
});

