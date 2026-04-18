"use client";

import { useState } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import GridBackground from "@/components/GridBackground";
import { Star, Truck, Shield, RefreshCcw, Lock, Percent, Info, X, CheckCircle2 } from "lucide-react";

const COMPANIONS = [
  {
    id: "ghost",
    name: "Ghost (Classic)",
    image: "/hero/ghostify.png",
    description: "The classic cute desk companion that watches over your loved ones gently.",
  },
  {
    id: "turtle",
    name: "Calm Turtle",
    image: "/robo_pic/A_tiny_cute_202604180127.jpeg",
    description: "A slow and steady companion. Great for calm and relaxed environments.",
  },
  {
    id: "panda",
    name: "White Panda",
    image: "/robo_pic/now_i_dont_202604180125.png",
    description: "Playful and cuddly. Perfect for lightening the mood and sparking joy.",
  },
  {
    id: "dragon",
    name: "Tiny Dragon",
    image: "/robo_pic/dragon_ortomi.png",
    description: "A fiercely loyal friend that looks out for your family fiercely but kindly.",
  },
  {
    id: "phoenix",
    name: "Little Phoenix",
    image: "/robo_pic/phoenix_ortomi.jpg",
    description: "A bright and energetic personality to keep the living space vibrant.",
  },
  {
    id: "fairy",
    name: "Fairy Companion",
    image: "/robo_pic/fairy_ortomi.png",
    description: "A mystical touch for a gentle and magical daily health ritual.",
  }
];

const PRICING_MODELS = [
  {
    id: "model_b",
    name: "Hardware + Separable Sub (Recommended)",
    upfront: "₹7,999",
    mrp: "₹10,500",
    discount: "-24%",
    description: "Hardware + 3 months subscription pre-paid. After 3 months: ₹999/month (or ₹9,999/year).",
    badge: "Recommended",
  },
  {
    id: "model_a",
    name: "Bundled",
    upfront: "₹15,999",
    mrp: "₹20,000",
    discount: "-20%",
    description: "One-time payment for Hardware + 12-month subscription. Auto-renewal: ₹11,999/yr.",
    badge: "",
  },
  {
    id: "model_c",
    name: "Razor and Blades",
    upfront: "₹1,999",
    mrp: "₹4,999",
    discount: "-60%",
    description: "Hardware cost only. Requires a ₹1,499/month × 6-month minimum commitment.",
    badge: "",
  }
];

export default function Shop() {
  const router = useRouter();
  const [selectedCompanion, setSelectedCompanion] = useState(COMPANIONS[0]);
  const [selectedPricing, setSelectedPricing] = useState(PRICING_MODELS[0]);
  const [showNotification, setShowNotification] = useState(false);
  const [showPlanDetails, setShowPlanDetails] = useState(false);

  const handleBuyNow = () => {
    setShowNotification(true);
    setTimeout(() => {
      setShowNotification(false);
      router.push("/#early-access");
    }, 2500);
  };

  return (
    <div className="relative min-h-screen overflow-visible font-sans bg-transparent">
      {/* Background layers (Same as Features section) */}
      <div
        className="fixed inset-0 dark:hidden -z-10"
        style={{
          background: `linear-gradient(to bottom, #FFFFFF 0vh, #DDE5ED 100vh, #FFFFFF 200vh, #DDE5ED 300vh, #FFFFFF 400vh, #DDE5ED 500vh, #FFFFFF 600vh, #DDE5ED 700vh, #FFFFFF 800vh, #DDE5ED 900vh, #FFFFFF 1000vh)`
        }}
      />
      <div
        className="fixed inset-0 bg-cover bg-top bg-no-repeat hidden dark:block -z-10"
        style={{ backgroundImage: "url('/bg.png')" }}
      />
      <div className="fixed inset-0 pointer-events-none -z-10">
        <GridBackground />
      </div>

      {/* Notification Toast */}
      {showNotification && (
        <div className="fixed top-24 left-1/2 -translate-x-1/2 z-50 animate-in fade-in slide-in-from-top-4 duration-300">
          <div className="bg-white border-2 border-blue-500 shadow-xl rounded-xl p-4 flex items-start gap-4 max-w-md mx-auto">
            <div className="bg-blue-100 text-blue-600 p-2 rounded-full flex-shrink-0">
              <Info size={24} />
            </div>
            <div>
              <h3 className="font-bold text-slate-900 text-base">We&apos;re building Oki-Doki!</h3>
              <p className="text-slate-600 text-sm mt-1">
                We are currently in the making process and will launch soon! Please join our early access waitlist below to be the first to know.
              </p>
            </div>
            <button 
              onClick={() => setShowNotification(false)}
              className="text-slate-400 hover:text-slate-600 p-1"
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {/* Content */}
      <div className="relative z-10 flex flex-col min-h-screen">
        <Header />

        <main className="flex-1 overflow-visible container mx-auto px-4 py-8 md:py-12 max-w-[1400px]">
          
          <div className="text-sm text-slate-500 mb-6 flex items-center gap-2">
            <span>Oki-Doki Devices</span>
            <span className="text-slate-300">›</span>
            <span>Companions</span>
            <span className="text-slate-300">›</span>
            <span className="font-medium text-slate-900">{selectedCompanion.name}</span>
          </div>

          <div className="flex flex-col lg:flex-row gap-8 lg:gap-12">
            
            {/* Left Column: Images */}
            <div className="flex flex-col-reverse md:flex-row gap-4 lg:w-[45%] lg:sticky lg:top-32 self-start">
              {/* Thumbnails */}
              <div className="flex md:flex-col gap-3 overflow-x-auto md:overflow-visible pb-2 md:pb-0 h-min">
                {COMPANIONS.map((companion) => (
                  <button
                    key={companion.id}
                    onClick={() => setSelectedCompanion(companion)}
                    className={`relative w-16 h-16 md:w-20 md:h-20 rounded-md border-2 overflow-hidden flex-shrink-0 bg-white transition-all
                      ${selectedCompanion.id === companion.id 
                        ? 'border-blue-500 shadow-md ring-1 ring-blue-500/50' 
                        : 'border-slate-200 hover:border-blue-300'}`}
                  >
                    <Image
                      src={companion.image}
                      alt={companion.name}
                      fill
                      className="object-cover p-1"
                    />
                  </button>
                ))}
              </div>
              
              {/* Main Image */}
              <div className="relative w-full aspect-square lg:aspect-auto lg:h-[500px] xl:h-[600px] bg-white rounded-xl border border-slate-200 shadow-sm flex items-center justify-center p-8 overflow-hidden group">
                <div className="absolute top-4 right-4 z-10 bg-white/80 backdrop-blur p-2 rounded-full shadow-sm cursor-pointer hover:bg-white text-slate-600 transition-colors border border-slate-100">
                   <Percent size={20} />
                </div>
                <Image
                  src={selectedCompanion.image}
                  alt={selectedCompanion.name}
                  fill
                  className="object-contain p-8 group-hover:scale-105 transition-transform duration-500 ease-out"
                  priority
                />
              </div>
            </div>

            {/* Right Column: Details */}
            <div className="flex flex-col lg:w-[55%]">
              <div className="border-b border-slate-200 pb-5 mb-5">
                <h1 className="text-3xl md:text-4xl font-semibold text-slate-900 tracking-tight leading-tight mb-3">
                  Oki-Doki: {selectedCompanion.name} Desk Companion
                </h1>
                
                <div className="flex items-center gap-4 mb-4 text-sm">
                  <div className="flex items-center text-amber-500">
                    <Star size={18} fill="currentColor" />
                    <Star size={18} fill="currentColor" />
                    <Star size={18} fill="currentColor" />
                    <Star size={18} fill="currentColor" />
                    <Star size={18} fill="currentColor" className="text-amber-200" />
                    <span className="ml-2 text-blue-600 font-medium hover:underline cursor-pointer">1,240 ratings</span>
                  </div>
                  <span className="text-slate-300">|</span>
                  <span className="text-blue-600 hover:underline cursor-pointer">Search this page</span>
                </div>
              </div>

              {/* Price Section */}
              <div className="mb-6">
                <div className="flex items-start gap-4 mb-1">
                  <span className="text-3xl font-light text-red-600">{selectedPricing.discount}</span>
                  <span className="text-4xl font-semibold text-slate-900">{selectedPricing.upfront}</span>
                </div>
                <div className="text-sm text-slate-500 mb-2">
                  M.R.P.: <span className="line-through">{selectedPricing.mrp}</span>
                </div>
                <p className="text-sm font-medium text-slate-700">Inclusive of all taxes</p>
                
                {/* Simulated Business Banner */}
                <p className="text-sm text-slate-700 mt-2">
                  With <span className="font-bold">Oki-Doki Care</span>, you receive a beautiful daily summary card and gentle trend alerts. You know they are okay, without surveillance.
                </p>
              </div>

              {/* Service Badges */}
              <div className="flex flex-wrap gap-4 py-4 border-y border-slate-200 mb-6">
                <div className="flex text-center flex-col justify-center items-center w-20">
                  <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center mb-2 text-slate-700">
                    <RefreshCcw size={20} strokeWidth={1.5} />
                  </div>
                  <span className="text-xs text-blue-600">10 days Exchange</span>
                </div>
                <div className="flex text-center flex-col justify-center items-center w-20">
                  <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center mb-2 text-slate-700">
                    <Truck size={20} strokeWidth={1.5} />
                  </div>
                  <span className="text-xs text-blue-600">Free Delivery</span>
                </div>
                <div className="flex text-center flex-col justify-center items-center w-20">
                  <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center mb-2 text-slate-700">
                    <Shield size={20} strokeWidth={1.5} />
                  </div>
                  <span className="text-xs text-blue-600">1 Year Warranty</span>
                </div>
                <div className="flex text-center flex-col justify-center items-center w-20">
                  <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center mb-2 text-slate-700">
                    <Lock size={20} strokeWidth={1.5} />
                  </div>
                  <span className="text-xs text-blue-600">Secure transaction</span>
                </div>
              </div>

              {/* Animal Decoration Selection */}
              <div className="mb-6 bg-white p-4 rounded-xl shadow-sm border border-slate-200">
                <div className="flex justify-between items-end mb-2">
                  <span className="text-base font-semibold text-slate-900">
                    Companion Style: <span className="font-bold">{selectedCompanion.name}</span>
                  </span>
                </div>
                <p className="text-sm text-slate-600 mb-4">{selectedCompanion.description}</p>
                <div className="flex flex-wrap gap-3">
                  {COMPANIONS.map((companion) => (
                    <button
                      key={companion.id}
                      onClick={() => setSelectedCompanion(companion)}
                      className={`px-4 py-2 text-sm font-medium rounded-md border-2 transition-all
                        ${selectedCompanion.id === companion.id 
                          ? 'border-blue-600 bg-blue-50 text-blue-800' 
                          : 'border-slate-200 bg-white hover:border-slate-300 text-slate-700'}`}
                    >
                      {companion.name}
                    </button>
                  ))}
                </div>
              </div>

              {/* Pricing Model Selection */}
              <div className="mb-8">
                <div className="flex justify-between items-end mb-3">
                  <span className="text-base font-semibold text-slate-900">
                    Select Care Plan
                  </span>
                  <button 
                    onClick={() => setShowPlanDetails(true)}
                    className="text-sm font-medium text-blue-600 hover:text-blue-800 hover:underline flex items-center gap-1"
                  >
                    Compare Plans <Info size={14} />
                  </button>
                </div>
                <div className="grid grid-cols-1 gap-3">
                  {PRICING_MODELS.map((model) => (
                    <div
                      key={model.id}
                      onClick={() => setSelectedPricing(model)}
                      className={`relative p-5 rounded-xl border-2 cursor-pointer transition-all flex flex-col sm:flex-row sm:items-center justify-between gap-4
                        ${selectedPricing.id === model.id 
                          ? 'border-orange-400 bg-amber-50/20' 
                          : 'border-slate-200 bg-white hover:border-slate-300'}`}
                    >
                      {model.badge && (
                        <div className="absolute -top-3 left-4 bg-orange-500 text-white text-[10px] font-bold px-2 py-1 rounded shadow-sm">
                          {model.badge}
                        </div>
                      )}
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1.5">
                           {selectedPricing.id === model.id ? (
                             <div className="w-5 h-5 rounded-full bg-orange-500 flex items-center justify-center border border-orange-500">
                               <div className="w-2 h-2 rounded-full bg-white flex-shrink-0"></div>
                             </div>
                           ) : (
                             <div className="w-5 h-5 rounded-full border-2 border-slate-300 flex-shrink-0"></div>
                           )}
                           <span className="font-semibold text-slate-900 text-lg leading-none">{model.name}</span>
                        </div>
                        <p className="text-sm text-slate-600 ml-7 leading-snug">{model.description}</p>
                      </div>
                      <div className="text-right sm:text-left ml-7 sm:ml-0 flex-shrink-0 mt-2 sm:mt-0">
                        <span className="text-2xl sm:text-xl font-bold text-slate-900">{model.upfront}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Actions */}
              <div className="flex flex-col sm:flex-row gap-3">
                <button 
                  onClick={handleBuyNow}
                  className="flex-1 bg-yellow-400 hover:bg-yellow-500 text-slate-900 px-6 py-4 rounded-full font-medium shadow-sm transition-colors flex justify-center items-center gap-2"
                >
                  Add to Cart
                </button>
                <button 
                  onClick={handleBuyNow}
                  className="flex-1 bg-orange-500 hover:bg-orange-600 text-white px-6 py-4 rounded-full font-medium shadow-sm transition-colors flex justify-center items-center gap-2"
                >
                  Buy Now
                </button>
              </div>
              
              <div className="mt-4 flex items-center gap-2 text-sm text-slate-500 justify-center">
                <Lock size={16} /> Secure checkout powered by Oki-Doki Care
              </div>

            </div>
          </div>
        </main>
        
        {/* Plan Details Modal */}
        {showPlanDetails && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 animate-in fade-in duration-200">
            <div className="bg-white rounded-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col">
              <div className="sticky top-0 bg-white border-b border-slate-100 flex items-center justify-between p-6 z-10">
                <div>
                  <h2 className="text-2xl font-bold text-slate-900">Subscription Plans Comparison</h2>
                  <p className="text-slate-500 text-sm mt-1">Care without the nag.</p>
                </div>
                <button 
                  onClick={() => setShowPlanDetails(false)}
                  className="bg-slate-100 hover:bg-slate-200 text-slate-600 rounded-full p-2 transition-colors"
                >
                  <X size={20} />
                </button>
              </div>

              <div className="p-6 space-y-8">
                {/* Model B */}
                <div className="bg-blue-50/50 border border-blue-200 rounded-xl p-5 relative overflow-hidden">
                  <div className="absolute top-0 right-0 bg-orange-500 text-white text-[10px] font-bold px-3 py-1 rounded-bl-lg uppercase tracking-wide">
                    Recommended
                  </div>
                  <h3 className="text-lg font-bold text-blue-900 mb-2 flex items-center gap-2">
                    <CheckCircle2 size={18} className="text-blue-600" />
                    Model B — Hardware + Separable Subscription
                  </h3>
                  <div className="text-slate-700 space-y-2 text-sm leading-relaxed mb-4">
                    <p><span className="font-semibold text-slate-900">Gift Box: ₹7,999</span> one-time (includes device + 3 months subscription pre-paid)</p>
                    <p>After 3 months: <span className="font-semibold text-slate-900">₹999/mo</span> or <span className="font-semibold text-slate-900">₹9,999/yr</span> (save ₹2,000)</p>
                    <p className="italic text-slate-500">Without active subscription, hardware still shows eyes but AI features pause.</p>
                  </div>
                  <div className="grid grid-cols-2 gap-4 text-sm mt-4 pt-4 border-t border-blue-200/50">
                    <div>
                      <span className="font-semibold text-emerald-600 block mb-1">Pros</span>
                      <ul className="text-slate-600 space-y-1 list-disc pl-4">
                        <li>Clean gift transaction</li>
                        <li>Aligns incentives</li>
                        <li>Monthly flexibility</li>
                      </ul>
                    </div>
                    <div>
                      <span className="font-semibold text-rose-600 block mb-1">Cons</span>
                      <ul className="text-slate-600 space-y-1 list-disc pl-4">
                        <li>Some churn after 3-mo trial</li>
                      </ul>
                    </div>
                  </div>
                </div>

                {/* Model A */}
                <div className="bg-white border text-sm border-slate-200 rounded-xl p-5 shadow-sm">
                  <h3 className="text-lg font-bold text-slate-800 mb-2">Model A — Bundled (like a phone plan)</h3>
                  <div className="text-slate-600 space-y-2 mb-4">
                    <p><span className="font-semibold text-slate-900">₹15,999</span> one-time (hardware + 12-mo subscription)</p>
                    <p>Auto-renewal <span className="font-semibold text-slate-900">₹11,999/yr</span></p>
                  </div>
                  <div className="grid grid-cols-2 gap-4 mt-4 pt-4 border-t border-slate-100">
                    <div>
                      <span className="font-semibold text-emerald-600 block mb-1">Pros</span>
                      <ul className="text-slate-600 space-y-1 list-disc pl-4">
                        <li>Simple & premium</li>
                        <li>No churn conversation</li>
                      </ul>
                    </div>
                    <div>
                      <span className="font-semibold text-rose-600 block mb-1">Cons</span>
                      <ul className="text-slate-600 space-y-1 list-disc pl-4">
                        <li>Sticker shock kills conversion</li>
                      </ul>
                    </div>
                  </div>
                </div>

                {/* Model C */}
                <div className="bg-white border text-sm border-slate-200 rounded-xl p-5 shadow-sm">
                  <h3 className="text-lg font-bold text-slate-800 mb-2">Model C — Razor-and-blades</h3>
                  <div className="text-slate-600 space-y-2 mb-4">
                    <p><span className="font-semibold text-slate-900">Hardware ₹1,999</span> (near breakeven)</p>
                    <p><span className="font-semibold text-slate-900">Subscription ₹1,499/mo</span> × 6-mo min commit</p>
                  </div>
                  <div className="grid grid-cols-2 gap-4 mt-4 pt-4 border-t border-slate-100">
                    <div>
                      <span className="font-semibold text-emerald-600 block mb-1">Pros</span>
                      <ul className="text-slate-600 space-y-1 list-disc pl-4">
                        <li>Low gift barrier</li>
                      </ul>
                    </div>
                    <div>
                      <span className="font-semibold text-rose-600 block mb-1">Cons</span>
                      <ul className="text-slate-600 space-y-1 list-disc pl-4">
                        <li>Commoditizes hardware</li>
                        <li>Subscription friction at gift moment</li>
                      </ul>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Footer */}
        <Footer />
      </div>
    </div>
  );
}
