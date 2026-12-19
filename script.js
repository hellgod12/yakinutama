// Load Products from JSON
async function loadProducts() {
    try {
        const response = await fetch('products.json');
        const products = await response.json();
        renderProducts(products);
    } catch (error) {
        console.error('Gagal memuat produk:', error);
    }
}

// Render Products to HTML
function renderProducts(products) {
    const produkGrid = document.querySelector('.produk-grid');
    if (!produkGrid) return;

    produkGrid.innerHTML = '';

    products.forEach((produk, index) => {
        const card = document.createElement('div');
        card.className = 'produk-card';
        card.style.opacity = '0';
        card.style.transform = 'translateY(30px)';
        card.style.transition = `all 0.6s ease-out ${index * 0.1}s`;

        // Format harga ke format Indonesia
        const formattedPrice = new Intl.NumberFormat('id-ID', {
            style: 'currency',
            currency: 'IDR',
            minimumFractionDigits: 0
        }).format(produk.harga);

        // Generate spesifikasi HTML
        const specsHTML = produk.spesifikasi.map(spec =>
            `<span class="spec">${spec}</span>`
        ).join('');

        // Generate WhatsApp link
        const whatsappMessage = encodeURIComponent(`Halo, saya tertarik dengan ${produk.nama}`);
        const whatsappLink = `https://wa.me/${produk.whatsapp}?text=${whatsappMessage}`;

        card.innerHTML = `
            <div class="produk-image">
                <img src="${produk.foto}" alt="${produk.nama}">
            </div>
            <div class="produk-info">
                <h3>${produk.nama}</h3>
                <p class="produk-desc">${produk.deskripsi}</p>
                <div class="produk-specs">
                    ${specsHTML}
                </div>
                <div class="produk-price">
                    <span class="price">${formattedPrice}</span>
                </div>
                <a href="${whatsappLink}" class="btn btn-order" target="_blank">
                    Pesan via WhatsApp
                </a>
            </div>
        `;

        produkGrid.appendChild(card);

        // Add 3D tilt effect
        card.addEventListener('mousemove', (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;
            const rotateX = (y - centerY) / 10;
            const rotateY = (centerX - x) / 10;

            card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) translateY(-10px)`;
        });

        card.addEventListener('mouseleave', () => {
            card.style.transform = 'perspective(1000px) rotateX(0) rotateY(0) translateY(0)';
        });

        // Observe for scroll animation
        observer.observe(card);
    });
}

// Loading Animation
window.addEventListener('load', () => {
    const loadingScreen = document.getElementById('loadingScreen');
    setTimeout(() => {
        loadingScreen.classList.add('hidden');
    }, 1000);

    // Load products after loading
    loadProducts();
});

// Typing Animation
const typingText = document.getElementById('typingText');
const phrases = ['Tenda Modern untuk Setiap Acara', 'Kualitas Terbaik untuk Petualangan Anda', 'Solusi Tenda untuk Segala Kebutuhan'];
let phraseIndex = 0;
let charIndex = 0;
let isDeleting = false;

function typeEffect() {
    const currentPhrase = phrases[phraseIndex];

    if (isDeleting) {
        typingText.textContent = currentPhrase.substring(0, charIndex - 1);
        charIndex--;
    } else {
        typingText.textContent = currentPhrase.substring(0, charIndex + 1);
        charIndex++;
    }

    if (!isDeleting && charIndex === currentPhrase.length) {
        isDeleting = true;
        setTimeout(typeEffect, 2000);
    } else if (isDeleting && charIndex === 0) {
        isDeleting = false;
        phraseIndex = (phraseIndex + 1) % phrases.length;
        setTimeout(typeEffect, 500);
    } else {
        setTimeout(typeEffect, isDeleting ? 50 : 100);
    }
}

typeEffect();

// Scroll Progress Bar
window.addEventListener('scroll', () => {
    const scrollProgress = document.getElementById('scrollProgress');
    const scrollTop = document.documentElement.scrollTop;
    const scrollHeight = document.documentElement.scrollHeight - document.documentElement.clientHeight;
    const progress = (scrollTop / scrollHeight) * 100;
    scrollProgress.style.width = progress + '%';
});

// Floating Particles
function createParticles() {
    const container = document.getElementById('particlesContainer');
    const particleCount = 50;

    for (let i = 0; i < particleCount; i++) {
        const particle = document.createElement('div');
        particle.className = 'particle';
        particle.style.left = Math.random() * 100 + '%';
        particle.style.animationDuration = (Math.random() * 20 + 10) + 's';
        particle.style.animationDelay = Math.random() * 20 + 's';
        particle.style.width = (Math.random() * 10 + 5) + 'px';
        particle.style.height = particle.style.width;
        particle.style.opacity = Math.random() * 0.5 + 0.2;
        container.appendChild(particle);
    }
}

createParticles();

// Parallax Scrolling
window.addEventListener('scroll', () => {
    const scrolled = window.pageYOffset;
    const parallaxElements = document.querySelectorAll('.hero, .kontak');

    parallaxElements.forEach(element => {
        const speed = 0.5;
        element.style.backgroundPositionY = scrolled * speed + 'px';
    });
});

// Smooth scroll untuk navigasi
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

// Animasi fade-in saat scroll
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

// Sticky header shadow
window.addEventListener('scroll', () => {
    const header = document.querySelector('.header');
    if (window.scrollY > 50) {
        header.style.boxShadow = '0 4px 20px rgba(0,0,0,0.2)';
    } else {
        header.style.boxShadow = '0 2px 10px rgba(0,0,0,0.1)';
    }
});

// Mobile menu toggle (untuk responsivitas tambahan)
function createMobileMenu() {
    const header = document.querySelector('.header .container');
    const nav = document.querySelector('.nav');
    
    // Cek jika sudah ada tombol menu
    if (document.querySelector('.menu-toggle')) return;
    
    // Buat tombol menu mobile
    const menuToggle = document.createElement('button');
    menuToggle.className = 'menu-toggle';
    menuToggle.innerHTML = '☰';
    menuToggle.style.cssText = `
        display: none;
        background: none;
        border: none;
        color: white;
        font-size: 1.5rem;
        cursor: pointer;
        padding: 10px;
    `;
    
    header.insertBefore(menuToggle, nav);
    
    // Tampilkan tombol hanya di mobile
    const checkMobile = () => {
        if (window.innerWidth <= 768) {
            menuToggle.style.display = 'block';
            nav.style.display = 'none';
            nav.style.flexDirection = 'column';
            nav.style.position = 'absolute';
            nav.style.top = '100%';
            nav.style.left = '0';
            nav.style.right = '0';
            nav.style.background = 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)';
            nav.style.padding = '20px';
            nav.style.boxShadow = '0 5px 10px rgba(0,0,0,0.1)';
        } else {
            menuToggle.style.display = 'none';
            nav.style.display = 'flex';
            nav.style.position = 'static';
            nav.style.padding = '0';
            nav.style.boxShadow = 'none';
        }
    };
    
    checkMobile();
    window.addEventListener('resize', checkMobile);
    
    // Toggle menu
    menuToggle.addEventListener('click', () => {
        if (nav.style.display === 'none' || nav.style.display === '') {
            nav.style.display = 'flex';
        } else {
            nav.style.display = 'none';
        }
    });
}

// Initialize mobile menu
createMobileMenu();

// Tambahkan efek hover pada tombol
document.querySelectorAll('.btn').forEach(btn => {
    btn.addEventListener('mouseenter', function() {
        this.style.transform = 'translateY(-2px)';
    });
    
    btn.addEventListener('mouseleave', function() {
        this.style.transform = 'translateY(0)';
    });
});

// Validasi nomor WhatsApp (opsional - untuk customisasi)
function validateWhatsAppNumber(number) {
    // Hapus karakter non-digit
    const cleanNumber = number.replace(/\D/g, '');
    
    // Pastikan dimulai dengan 62 atau 0
    if (cleanNumber.startsWith('0')) {
        return '62' + cleanNumber.substring(1);
    }
    
    return cleanNumber;
}

// Mouse Trail Effect
const mouseTrail = [];
const trailLength = 20;

document.addEventListener('mousemove', (e) => {
    mouseTrail.push({ x: e.clientX, y: e.clientY });

    if (mouseTrail.length > trailLength) {
        mouseTrail.shift();
    }

    // Create trail dots
    const existingTrail = document.querySelectorAll('.mouse-trail-dot');
    existingTrail.forEach(dot => dot.remove());

    mouseTrail.forEach((pos, index) => {
        const dot = document.createElement('div');
        dot.className = 'mouse-trail-dot';
        dot.style.cssText = `
            position: fixed;
            left: ${pos.x}px;
            top: ${pos.y}px;
            width: ${8 - index * 0.3}px;
            height: ${8 - index * 0.3}px;
            background: linear-gradient(135deg, #667eea, #764ba2);
            border-radius: 50%;
            pointer-events: none;
            z-index: 9998;
            opacity: ${1 - index / trailLength};
            transition: all 0.1s ease;
        `;
        document.body.appendChild(dot);
    });
});

// Counter Animation for elements
function animateCounter(element, target, duration = 2000) {
    let start = 0;
    const increment = target / (duration / 16);

    const timer = setInterval(() => {
        start += increment;
        if (start >= target) {
            element.textContent = target;
            clearInterval(timer);
        } else {
            element.textContent = Math.floor(start);
        }
    }, 16);
}

// Console log untuk debugging
console.log('Website YAKINUTAMA berhasil dimuat!');
console.log('Untuk mengubah produk, edit file products.json');
console.log('Untuk mengubah nomor WhatsApp, edit field "whatsapp" di products.json');
