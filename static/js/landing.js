// Landing Page JavaScript - Modern, Clean Implementation

/**
 * Initialize the landing page functionality
 */
document.addEventListener('DOMContentLoaded', function() {
    initializeLucideIcons();
    initializeScrollEffects();
    initializeAnimations();
    initializeNavigation();
});

/**
 * Initialize Lucide icons
 */
function initializeLucideIcons() {
    if (typeof lucide !== 'undefined') {
        lucide.createIcons();
    }
}

/**
 * Initialize scroll effects for smooth animations with improved performance
 */
function initializeScrollEffects() {
    // Add scroll-based animations with Intersection Observer
    const observerOptions = {
        threshold: [0.1, 0.3],
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver(function(entries) {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                // Add staggered animation delays for grid items
                const gridItems = entry.target.parentElement?.querySelectorAll('.feature-card, .new-feature-card, .tech-item');
                if (gridItems && gridItems.length > 1) {
                    Array.from(gridItems).forEach((item, index) => {
                        setTimeout(() => {
                            item.classList.add('animate-fade-in');
                        }, index * 100); // Stagger by 100ms
                    });
                } else {
                    entry.target.classList.add('animate-fade-in');
                }
                
                // Unobserve after animation to improve performance
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    // Observe all animated elements
    const animatedElements = document.querySelectorAll('.feature-card, .new-feature-card, .tech-item');
    animatedElements.forEach(el => {
        observer.observe(el);
    });

    // Hero section scrolls naturally without parallax for smooth section transitions
}

/**
 * Initialize subtle animations
 */
function initializeAnimations() {
    // Add CSS animation classes
    const style = document.createElement('style');
    style.textContent = `
        @keyframes fadeInUp {
            from {
                opacity: 0;
                transform: translateY(30px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .animate-fade-in {
            animation: fadeInUp 0.6s ease-out forwards;
        }

        .feature-card,
        .new-feature-card,
        .tech-item {
            opacity: 0;
            transform: translateY(30px);
            transition: all 0.6s ease-out;
        }

        .feature-card.animate-fade-in,
        .new-feature-card.animate-fade-in,
        .tech-item.animate-fade-in {
            opacity: 1;
            transform: translateY(0);
        }
    `;
    document.head.appendChild(style);
}

/**
 * Initialize navigation functionality with improved UX
 */
function initializeNavigation() {
    // Smooth scroll for anchor links with offset for fixed header
    const anchorLinks = document.querySelectorAll('a[href^="#"]');
    anchorLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            const targetId = this.getAttribute('href');
            const target = document.querySelector(targetId);
            
            if (target) {
                const headerHeight = document.querySelector('.header').offsetHeight;
                const targetPosition = target.offsetTop - headerHeight - 20; // 20px extra padding
                
                window.scrollTo({
                    top: targetPosition,
                    behavior: 'smooth'
                });

                // Update URL without jumping
                if (history.pushState) {
                    history.pushState(null, null, targetId);
                }
            }
        });
    });

    // Add scroll-to-top functionality
    addScrollToTopButton();

    // Add loading states for all interactive elements
    addInteractionFeedback();
}

/**
 * Add interaction feedback for better UX
 */
function addInteractionFeedback() {
    // Add ripple effect for buttons
    const buttons = document.querySelectorAll('.btn, .cta-button, .admin-link');
    buttons.forEach(button => {
        button.addEventListener('click', function(e) {
            const ripple = document.createElement('span');
            const rect = this.getBoundingClientRect();
            const size = Math.max(rect.width, rect.height);
            const x = e.clientX - rect.left - size / 2;
            const y = e.clientY - rect.top - size / 2;
            
            ripple.style.cssText = `
                position: absolute;
                left: ${x}px;
                top: ${y}px;
                width: ${size}px;
                height: ${size}px;
                border-radius: 50%;
                background: rgba(255, 255, 255, 0.3);
                transform: scale(0);
                animation: ripple 0.6s ease-out;
                pointer-events: none;
            `;
            
            // Add ripple animation CSS if not already added
            if (!document.querySelector('#ripple-style')) {
                const style = document.createElement('style');
                style.id = 'ripple-style';
                style.textContent = `
                    @keyframes ripple {
                        to {
                            transform: scale(2);
                            opacity: 0;
                        }
                    }
                `;
                document.head.appendChild(style);
            }
            
            this.style.position = 'relative';
            this.style.overflow = 'hidden';
            this.appendChild(ripple);
            
            setTimeout(() => {
                if (ripple.parentNode) {
                    ripple.remove();
                }
            }, 600);
        });
    });

    // Add hover effects for cards with better performance
    const cards = document.querySelectorAll('.feature-card, .new-feature-card, .tech-item');
    cards.forEach(card => {
        let hoverTimeout;
        
        card.addEventListener('mouseenter', function() {
            clearTimeout(hoverTimeout);
            this.style.willChange = 'transform, box-shadow';
        });

        card.addEventListener('mouseleave', function() {
            hoverTimeout = setTimeout(() => {
                this.style.willChange = 'auto';
            }, 300);
        });
    });
}

/**
 * Add scroll-to-top button with improved UX
 */
function addScrollToTopButton() {
    const scrollButton = document.createElement('button');
    scrollButton.innerHTML = '<i data-lucide="arrow-up"></i>';
    scrollButton.className = 'scroll-to-top';
    scrollButton.setAttribute('aria-label', 'Scroll to top');
    scrollButton.setAttribute('title', 'Back to top');
    
    // Add styles for the scroll button
    const style = document.createElement('style');
    style.textContent = `
        .scroll-to-top {
            position: fixed;
            bottom: 2rem;
            right: 2rem;
            width: 3rem;
            height: 3rem;
            background: var(--primary);
            color: white;
            border: none;
            border-radius: 50%;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: var(--shadow-lg);
            opacity: 0;
            transform: translateY(20px) scale(0.8);
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
            z-index: 1000;
            backdrop-filter: blur(8px);
        }

        .scroll-to-top.visible {
            opacity: 1;
            transform: translateY(0) scale(1);
        }

        .scroll-to-top:hover {
            background: var(--primary-dark);
            transform: translateY(-2px) scale(1.05);
            box-shadow: var(--shadow-xl);
        }

        .scroll-to-top:active {
            transform: translateY(0) scale(0.95);
            box-shadow: var(--shadow-md);
        }

        .scroll-to-top:focus {
            outline: 2px solid var(--primary-light);
            outline-offset: 2px;
        }

        @media (max-width: 768px) {
            .scroll-to-top {
                width: 2.75rem;
                height: 2.75rem;
                bottom: 1.5rem;
                right: 1.5rem;
            }
        }

        @media (max-width: 480px) {
            .scroll-to-top {
                width: 2.5rem;
                height: 2.5rem;
                bottom: 1rem;
                right: 1rem;
            }
        }
    `;
    document.head.appendChild(style);
    
    document.body.appendChild(scrollButton);

    let ticking = false;

    // Show/hide scroll button based on scroll position with throttling
    function updateScrollButton() {
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        
        if (scrollTop > 500) {
            scrollButton.classList.add('visible');
        } else {
            scrollButton.classList.remove('visible');
        }
        
        ticking = false;
    }

    function requestScrollUpdate() {
        if (!ticking) {
            requestAnimationFrame(updateScrollButton);
            ticking = true;
        }
    }

    window.addEventListener('scroll', requestScrollUpdate, { passive: true });

    // Smooth scroll to top when clicked
    scrollButton.addEventListener('click', function() {
        // Add loading state
        this.style.pointerEvents = 'none';
        this.style.opacity = '0.7';
        
        window.scrollTo({
            top: 0,
            behavior: 'smooth'
        });
        
        // Reset button state after scroll
        setTimeout(() => {
            this.style.pointerEvents = 'auto';
            this.style.opacity = '1';
        }, 800);
    });

    // Initialize icons for the new button
    setTimeout(() => {
        if (typeof lucide !== 'undefined') {
            lucide.createIcons();
        }
    }, 100);
}

/**
 * Add loading states and progressive enhancement
 */
function addProgressiveEnhancements() {
    // Add loading state for CTA button
    const ctaButton = document.querySelector('.cta-button');
    if (ctaButton) {
        ctaButton.addEventListener('click', function() {
            // Add loading state if it's a form submission or async action
            this.style.opacity = '0.8';
            setTimeout(() => {
                this.style.opacity = '1';
            }, 200);
        });
    }

    // Add hover effects for feature cards
    const featureCards = document.querySelectorAll('.feature-card, .new-feature-card');
    featureCards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-8px)';
        });

        card.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(-4px)';
        });
    });
}

// Initialize progressive enhancements after DOM is loaded
document.addEventListener('DOMContentLoaded', addProgressiveEnhancements);

/**
 * Handle responsive navigation for mobile and sticky header behavior
 */
function handleMobileNavigation() {
    const header = document.querySelector('.header');
    let lastScrollTop = 0;
    let ticking = false;

    function updateHeader() {
        const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
        
        // Add scrolled class for styling changes
        if (scrollTop > 100) {
            header.classList.add('scrolled');
        } else {
            header.classList.remove('scrolled');
        }
        
        // Hide header when scrolling down, show when scrolling up
        if (scrollTop > lastScrollTop && scrollTop > 150) {
            // Scrolling down and past the threshold
            header.classList.add('hidden');
        } else if (scrollTop < lastScrollTop) {
            // Scrolling up
            header.classList.remove('hidden');
        }
        
        // Always show header when near the top
        if (scrollTop < 100) {
            header.classList.remove('hidden');
        }
        
        lastScrollTop = scrollTop <= 0 ? 0 : scrollTop;
        ticking = false;
    }

    function requestHeaderUpdate() {
        if (!ticking) {
            requestAnimationFrame(updateHeader);
            ticking = true;
        }
    }

    // Use passive listeners for better performance
    window.addEventListener('scroll', requestHeaderUpdate, { passive: true });

    // Handle resize events
    window.addEventListener('resize', function() {
        // Reset header state on resize
        header.classList.remove('hidden', 'scrolled');
        lastScrollTop = 0;
    });
}

// Initialize mobile navigation
document.addEventListener('DOMContentLoaded', handleMobileNavigation);

/**
 * Add keyboard accessibility
 */
function addKeyboardAccessibility() {
    // Add focus management for better accessibility
    const focusableElements = document.querySelectorAll(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    );

    focusableElements.forEach(element => {
        element.addEventListener('focus', function() {
            this.style.outline = '2px solid var(--primary)';
            this.style.outlineOffset = '2px';
        });

        element.addEventListener('blur', function() {
            this.style.outline = 'none';
        });
    });

    // Add keyboard navigation for cards
    const cards = document.querySelectorAll('.feature-card, .new-feature-card');
    cards.forEach(card => {
        card.setAttribute('tabindex', '0');
        card.setAttribute('role', 'article');
        
        card.addEventListener('keydown', function(e) {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                // Trigger any click actions if needed
                this.click();
            }
        });
    });
}

// Initialize accessibility features
document.addEventListener('DOMContentLoaded', addKeyboardAccessibility);