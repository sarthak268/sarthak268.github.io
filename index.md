---
layout: page
permalink: /
---

<section class="home-hero" aria-labelledby="home-title">
    <div class="hero-copy">
        <h1 id="home-title">Building scientific <span>superintelligence.</span></h1>
        <p class="hero-intro">I build robotics and AI systems to advance scientific discovery.</p>
        <nav class="hero-actions" aria-label="Social profiles">
            {% for profile in site.data.social_profiles %}
            <a class="text-link" href="{{ profile.url | escape }}" target="_blank" rel="noopener noreferrer">
                <img class="hero-social-logo{% if profile.monochrome %} hero-social-logo-mono{% endif %}" src="{{ profile.logo | relative_url }}" width="14" height="14" alt="">
                {{ profile.name }} <span aria-hidden="true">↗</span>
            </a>
            {% endfor %}
        </nav>
    </div>
    <figure class="home-portrait">
        <img class="portrait-photo" src="/img/me.jpg" alt="Sarthak Bhagat in the mountains" width="600" height="800" fetchpriority="high">
        <figcaption>Curious about intelligence and more.</figcaption>
    </figure>
</section>

<section class="home-section" aria-labelledby="background-title">
    <div class="section-heading">
        <h2 id="background-title">About</h2>
    </div>
    <div class="section-body home-bio">
        <p>I’m the first hire at <a href="https://warp.xyz">Warp Sciences</a>, co-leading the robot learning effort. We’re building robots to automate scientific discovery, starting with small molecules.</p>
        <p>Previously, I was a research engineer at <a href="https://www.1x.tech/">1X Technologies</a>, contributing to <a href="https://www.1x.tech/discover/redwood-mobility">Redwood AI</a> and the <a href="https://www.1x.tech/discover/world-model-self-learning">1X World Model</a>. Before that, I was the first hire and founding research engineer at <a href="https://www.generalrobotics.company/">General Robotics</a>. I led sim2real reinforcement learning and technical business development, working across humanoids, quadrupeds, and manipulator arms. I hold an MS in Robotics from Carnegie Mellon University.</p>
        <details class="earlier-chapters">
            <summary>The earlier chapters</summary>
            <p>My first taste of startup life was at <a href="https://preimage.ai/">Preimage</a>, working on 3D reconstruction. Before that, I was a visiting researcher at the <a href="https://www.clvrai.com/">CLVR Lab</a>, USC, working on continual skill learning, and a research assistant at <a href="https://declare-lab.github.io/">SUTD</a>, working on vision language models.</p>
            <p>My path into AI started during my B.Tech (with honors) at <a href="https://www.iiitd.ac.in/">IIIT-Delhi</a>. I got my first taste of robotics with the <a href="https://sites.google.com/iiitd.ac.in/iiitd-alive/home">ALIVE</a> autonomous driving team, interned at the <a href="https://sutdbrain.wordpress.com/about/">SUTD Brain Lab</a> working on representation learning and at <a href="https://www.eng.nus.edu.sg/bme/staff/ren-hongliang/">NUS</a> working on medical robotics, and spent much of my undergrad buried in research.</p>
        </details>
        <a class="text-link" href="/journey/">Follow the full journey <span aria-hidden="true">→</span></a>
    </div>
</section>

<section class="home-section home-section-compact" aria-labelledby="research-title">
    <div class="section-heading">
        <h2 id="research-title">Selected work</h2>
        <a class="text-link" href="/publications/">All publications <span aria-hidden="true">→</span></a>
    </div>
    <div class="section-body selected-work">
        <a class="work-item" href="https://www.1x.tech/discover/world-model-self-learning" target="_blank" rel="noopener noreferrer">
            <div class="work-meta"><span>WORLD MODELS</span><span>1X TECHNOLOGIES</span></div>
            <div class="work-content">
                <img class="work-image" src="/img/work/world-model.webp" alt="NEO displayed on a television in the 1X World Model project" width="960" height="504" loading="lazy" decoding="async">
                <div class="work-copy">
                    <h3>1X World Model <span aria-hidden="true">↗</span></h3>
                    <p>A generative world model that predicts how robot actions shape what happens next.</p>
                </div>
            </div>
        </a>
        <a class="work-item" href="https://genrobo.github.io/DreamControl/" target="_blank" rel="noopener noreferrer">
            <div class="work-meta"><span>HUMANOID CONTROL</span><span>GENERAL ROBOTICS</span></div>
            <div class="work-content">
                <img class="work-image" src="/img/work/dreamcontrol-skills-clean.png" alt="DreamControl humanoid skills: opening a drawer, bimanual picking, picking an object, and pressing a button" width="1536" height="1024" loading="lazy" decoding="async">
                <div class="work-copy">
                    <h3>Humanoid Skill Learning <span aria-hidden="true">↗</span></h3>
                    <p>Human-inspired whole-body humanoid control for scene interaction via guided diffusion.</p>
                </div>
            </div>
        </a>
        <a class="work-item" href="https://www.generalrobotics.company/post/agentic-robotics" target="_blank" rel="noopener noreferrer">
            <div class="work-meta"><span>AGENTIC ARCHITECTURES</span><span>GENERAL ROBOTICS</span></div>
            <div class="work-content">
                <img class="work-image" src="/img/work/agentic-manipulation.png" alt="A robotic arm placing a metal cup into a bin while clearing objects from a table" width="2734" height="1846" loading="lazy" decoding="async">
                <div class="work-copy">
                    <h3>Agentic Robotics <span aria-hidden="true">↗</span></h3>
                    <p>Design principles and model abilities for agentic architectures in robotics.</p>
                </div>
            </div>
        </a>
    </div>
</section>

<section class="home-section home-section-compact" aria-labelledby="outside-title">
    <div class="section-heading">
        <h2 id="outside-title">Beyond work</h2>
    </div>
    <div class="section-body">
        <p class="outside-intro">Outside of work, I enjoy exploring physics, following football and tennis, and discovering great places to eat. My food finds are on <a href="https://beliapp.co/app/sarthakbhagat">Beli</a>.</p>
        <div class="explore-grid">
            <a class="explore-link" href="/bookshelf/"><span>Bookshelf <span aria-hidden="true">↗</span></span><small>What I'm reading</small></a>
            <a class="explore-link" href="/travel/"><span>Travel <span aria-hidden="true">↗</span></span><small>Places and perspectives</small></a>
            <a class="explore-link" href="https://www.instagram.com/shot.by.sarthak/" target="_blank" rel="noopener noreferrer"><span>Photography <span aria-hidden="true">↗</span></span><small>Through my lens</small></a>
            <a class="explore-link" href="/100_things/"><span>100 things <span aria-hidden="true">↗</span></span><small>A life to keep exploring</small></a>
        </div>
    </div>
</section>

<section class="contact-section" aria-labelledby="contact-title">
    <h2 id="contact-title">Say hello</h2>
    <p class="contact-row"><span>For collaborations, questions, or a good conversation.</span> <a class="contact-email" href="mailto:sarthakbhagatoutreach@gmail.com">sarthakbhagatoutreach@gmail.com <span aria-hidden="true">↗</span></a></p>
</section>
