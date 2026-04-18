"use client";
import dynamic from 'next/dynamic';

const CircularGallery = dynamic(() => import('@/components/ui/CircularGallery.jsx'), { ssr: false });

export default function CompanionGallery() {
  const images = [
    { image: '/robo_pic/A_tiny_cute_202604180127.jpeg', text: 'Classic Turtle' },
    { image: '/robo_pic/now_i_dont_202604180125.png', text: 'White Panda' },
    { image: '/robo_pic/dragon_ortomi.png', text: 'Tiny Dragon' },
    { image: '/robo_pic/phoenix_ortomi.jpg', text: 'Little Phoenix' },
    { image: '/robo_pic/fairy_ortomi.png', text: 'Fairy Companion' },
  ];

  return (
    <section className="bg-transparent pt-32 md:pt-48 pb-16 flex flex-col items-center overflow-hidden">
      <div className="container mx-auto px-4 md:px-6 relative z-10 flex flex-col items-center text-center">
        <h2 className="text-3xl md:text-5xl font-bold text-slate-900 tracking-tight mb-4">
          Choose Their Companion
        </h2>
        <p className="text-lg text-slate-600 max-w-xl mx-auto mb-8">
          Personalize Oki-Doki to match their style. From a calm turtle to a playful dragon.
        </p>
      </div>

      <div style={{ height: '500px', width: '100%', position: 'relative' }}>
        <CircularGallery 
          items={images} 
          bend={3} 
          textColor="#1e293b" 
          borderRadius={0.05} 
          scrollEase={0.05}
          scrollSpeed={3}
        />
      </div>
    </section>
  );
}
