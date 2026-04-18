"use client";

import React from "react";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import GridBackground from "@/components/GridBackground";
import MagicBento from "@/components/MagicBento";
import {
  BarChart,
  Bar,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { CheckCircle2, XCircle, Zap, TrendingUp, Users } from "lucide-react";

const forecastData = [
  { year: "Y1", device: 1.6, subscription: 0.5, total: 2.1, units: 2000, subs: 800, phase: "Proof" },
  { year: "Y2", device: 8.0, subscription: 3.0, total: 11.0, units: 10000, subs: 5000, phase: "" },
  { year: "Y3", device: 28.0, subscription: 10.8, total: 38.8, units: 35000, subs: 18000, phase: "Channel" },
  { year: "Y4", device: 64.0, subscription: 27.0, total: 91.0, units: 80000, subs: 45000, phase: "" },
  { year: "Y5", device: 128.0, subscription: 57.0, total: 185.0, units: 160000, subs: 95000, phase: "Scale" },
];

export default function BusinessModel() {
  return (
    <div className="relative min-h-screen overflow-visible font-sans bg-transparent text-slate-800">
      {/* Background layers */}
      <div
        className="fixed inset-0 dark:hidden -z-10"
        style={{
          background: `linear-gradient(to bottom, #FFFFFF 0vh, #DDE5ED 100vh, #FFFFFF 200vh, #DDE5ED 300vh, #FFFFFF 400vh, #DDE5ED 500vh, #FFFFFF 600vh, #DDE5ED 700vh, #FFFFFF 800vh, #DDE5ED 900vh, #FFFFFF 1000vh)`,
        }}
      />
      <div
        className="fixed inset-0 bg-cover bg-top bg-no-repeat hidden dark:block -z-10"
        style={{ backgroundImage: "url('/bg.png')" }}
      />
      <div className="fixed inset-0 pointer-events-none -z-10">
        <GridBackground />
      </div>

      <div className="relative z-10 flex flex-col min-h-screen">
        <Header />

        <main className="flex-1 container mx-auto px-4 py-8 md:py-16 max-w-[1200px]">
          {/* Header */}
          <div className="mb-12">
            <h1 className="text-4xl md:text-5xl font-bold text-slate-900 tracking-tight leading-tight mb-4">
              Oki-Doki — Market & Business Analysis
            </h1>
            <p className="text-xl text-slate-600 font-medium">
              Care-tech desk companion • gifted hardware + recurring subscription • India-first
            </p>
          </div>

          {/* User & Adoption Growth */}
          <section className="mb-20 animate-in fade-in slide-in-from-bottom-4 duration-500 delay-150">
            <h2 className="text-sm uppercase tracking-widest text-slate-500 font-bold mb-2">User base & Adoption</h2>
            <p className="text-slate-500 text-sm mb-6">Cumulative active devices vs. active recurring subscriptions.</p>
            
            <div className="w-full pt-4">
              <div className="h-[400px] w-full">
                <h3 className="font-bold text-slate-800 mb-6 flex items-center gap-2">
                  <Users size={20} className="text-emerald-500" />
                  Network Effects Scale
                </h3>
                <ResponsiveContainer width="100%" height="85%">
                  <AreaChart
                    data={forecastData}
                    margin={{ top: 20, right: 30, left: 10, bottom: 5 }}
                  >
                    <defs>
                      <linearGradient id="colorUnits" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3}/>
                        <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
                      </linearGradient>
                      <linearGradient id="colorSubs" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.3}/>
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0}/>
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                    <XAxis 
                      dataKey="year" 
                      axisLine={false} 
                      tickLine={false} 
                      tick={{fill: '#64748b', fontSize: 13, fontWeight: 600}} 
                      dy={10}
                    />
                    <YAxis 
                      axisLine={false} 
                      tickLine={false} 
                      tick={{fill: '#94a3b8', fontSize: 13}} 
                      tickFormatter={(value) => value >= 1000 ? `${(value / 1000).toFixed(0)}k` : value}
                    />
                    <Tooltip
                      cursor={{stroke: '#cbd5e1', strokeWidth: 2, strokeDasharray: '5 5', fill: 'transparent'}}
                      contentStyle={{backgroundColor: 'rgba(255, 255, 255, 0.9)', backdropFilter: 'blur(8px)', borderRadius: '12px', border: '1px solid rgba(226, 232, 240, 0.8)', boxShadow: '0 10px 25px -5px rgba(0, 0, 0, 0.1)', padding: '12px 16px', fontWeight: 500}}
                      formatter={(value) => [new Intl.NumberFormat('en-IN').format(Number(value)), undefined]}
                      itemStyle={{fontWeight: 600}}
                    />
                    <Legend 
                      iconType="circle" 
                      wrapperStyle={{paddingTop: '20px', fontSize: '13px', fontWeight: 500}} 
                    />
                    <Area type="monotone" dataKey="units" name="Active Devices" stroke="#3b82f6" strokeWidth={3} fillOpacity={1} fill="url(#colorUnits)" activeDot={{r: 6, strokeWidth: 0, fill: '#3b82f6'}} />
                    <Area type="monotone" dataKey="subs" name="Active Subscriptions" stroke="#10b981" strokeWidth={3} fillOpacity={1} fill="url(#colorSubs)" activeDot={{r: 6, strokeWidth: 0, fill: '#10b981'}} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          </section>
          {/* Positioning */}
          <section className="mb-16 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="bg-slate-900 text-white rounded-2xl p-8 shadow-xl hover:-translate-y-1 hover:shadow-2xl transition-all duration-300">
              <h2 className="text-xs uppercase tracking-widest text-slate-400 font-semibold mb-4">Positioning</h2>
              <p className="text-2xl md:text-3xl font-medium leading-relaxed mb-8">
                A gifted companion that sits on a laptop, builds a daily ritual, and gives gifters peace-of-mind signals — not surveillance.
              </p>
              <div className="flex flex-wrap gap-3">
                {["Aging at home", "Remote caregiving", "AI companions", "Buyer ≠ user", "Zero behavior change"].map((tag) => (
                  <span key={tag} className="bg-slate-800 border border-slate-700 px-4 py-1.5 rounded-full text-sm text-slate-300">
                    {tag}
                  </span>
                ))}
              </div>
            </div>
          </section>

          {/* Core Insight */}
          <section className="mb-16">
            <h2 className="text-sm uppercase tracking-widest text-slate-500 font-bold mb-6">Core Insight — Why Oki-Doki Wins</h2>
            <div className="grid md:grid-cols-3 gap-6 mb-6">
              <div className="bg-white/40 backdrop-blur-md border text-sm border-white/60 rounded-xl p-6 shadow-sm hover:shadow-md hover:-translate-y-1 transition-all duration-300">
                <div className="flex justify-between items-start mb-3">
                  <h3 className="font-bold text-slate-800 text-lg">Health apps fail</h3>
                  <XCircle className="text-rose-500" size={20} />
                </div>
                <p className="text-slate-600">Users won&apos;t open them. Self-tracking requires sustained motivation that fades.</p>
              </div>
              <div className="bg-white/40 backdrop-blur-md border text-sm border-white/60 rounded-xl p-6 shadow-sm hover:shadow-md hover:-translate-y-1 transition-all duration-300">
                <div className="flex justify-between items-start mb-3">
                  <h3 className="font-bold text-slate-800 text-lg">Wearables fail</h3>
                  <XCircle className="text-rose-500" size={20} />
                </div>
                <p className="text-slate-600">Require purchase + daily compliance. Many elders quietly opt out within weeks.</p>
              </div>
              <div className="bg-white/40 backdrop-blur-md border text-sm border-white/60 rounded-xl p-6 shadow-sm hover:shadow-md hover:-translate-y-1 transition-all duration-300">
                <div className="flex justify-between items-start mb-3">
                  <h3 className="font-bold text-slate-800 text-lg">Cameras fail</h3>
                  <XCircle className="text-rose-500" size={20} />
                </div>
                <p className="text-slate-600">Trigger &quot;surveillance&quot; discomfort. Damage the relationship they&apos;re meant to support.</p>
              </div>
            </div>
            
            <div className="bg-emerald-50/50 backdrop-blur-md border border-emerald-200 rounded-xl p-8 shadow-sm hover:shadow-md hover:-translate-y-1 transition-all duration-300">
              <div className="flex items-center gap-3 mb-4">
                <CheckCircle2 className="text-emerald-600" size={24} />
                <h3 className="text-xl font-bold text-emerald-900">Oki-Doki: turn check-ins into a relationship ritual</h3>
              </div>
              <p className="text-emerald-800 leading-relaxed">
                90-second daily touchpoint with a friendly character. Ambient, cute, and present at the laptop — the place elders already are. The product is not data collection; it&apos;s <strong className="font-bold">reassurance</strong>. Daily ritual + multimodal context → structured care signals → personalization → retention moat.
              </p>
            </div>
          </section>

          {/* Target Segments */}
          <section className="mb-16">
            <h2 className="text-sm uppercase tracking-widest text-slate-500 font-bold mb-6">Target Segments</h2>
            <div className="w-full">
              <MagicBento 
                textAutoHide={false}
                enableStars={true}
                enableSpotlight={true}
                enableBorderGlow={true}
                enableTilt={true}
                enableMagnetism={true}
                clickEffect={true}
                spotlightRadius={300}
                particleCount={12}
                glowColor="132, 0, 255"
              />
            </div>
          </section>
          {/* 5-Year Forecast */}
          <section className="mb-16">
            <h2 className="text-sm uppercase tracking-widest text-slate-500 font-bold mb-2">5-Year Forecast</h2>
            <p className="text-slate-500 text-sm mb-6">MODEL B PRICING • BASE SCENARIO • Device ₹7,999 • Subscription ₹9,999/yr • 60% attach rate • 25% annual churn • Device GM 40% • Sub GM 85%</p>
            
            <div className="w-full pt-4">
              <div className="flex flex-col lg:flex-row justify-between gap-8 mb-8">
                <div className="flex-1 w-full h-[400px]">
                  <h3 className="font-bold text-slate-800 mb-6 flex items-center gap-2">
                    <TrendingUp size={20} className="text-blue-500" />
                    Revenue Mix Over Time (Cr ₹)
                  </h3>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={forecastData}
                      margin={{ top: 20, right: 30, left: 20, bottom: 5 }}
                      barSize={40}
                    >
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                      <XAxis 
                        dataKey="year" 
                        axisLine={false} 
                        tickLine={false} 
                        tick={{fill: '#64748b', fontSize: 13, fontWeight: 600}} 
                        dy={10}
                      />
                      <YAxis 
                        axisLine={false} 
                        tickLine={false} 
                        tick={{fill: '#94a3b8', fontSize: 13}} 
                        tickFormatter={(value) => `₹${value} Cr`}
                      />
                      <Tooltip
                        cursor={{fill: '#f8fafc'}}
                        contentStyle={{borderRadius: '12px', border: 'none', boxShadow: '0 10px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1)', padding: '12px 16px', fontWeight: 500}}
                        formatter={(value) => [`₹${value} Cr`, undefined]}
                        itemStyle={{fontWeight: 600}}
                      />
                      <Legend 
                        iconType="circle" 
                        wrapperStyle={{paddingTop: '20px', fontSize: '13px', fontWeight: 500}} 
                      />
                      <Bar dataKey="device" name="Device Rev." stackId="a" fill="#1e40af" radius={[0, 0, 4, 4]} />
                      <Bar dataKey="subscription" name="Subscription Rev." stackId="a" fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                
                {/* Data Table embedded for extra details */}
                <div className="lg:w-1/3">
                  <div className="overflow-x-auto bg-white/40 backdrop-blur-xl rounded-2xl border border-white/60 shadow-sm p-2">
                    <table className="w-full text-sm text-left">
                      <thead className="text-xs text-slate-500 uppercase bg-white/40">
                        <tr>
                          <th className="px-4 py-3 rounded-tl-xl rounded-bl-xl font-bold">Year</th>
                          <th className="px-4 py-3 font-bold text-right rounded-tr-xl rounded-br-xl">Total Rev.</th>
                        </tr>
                      </thead>
                      <tbody>
                        {forecastData.map((row) => (
                          <tr key={row.year} className="border-b border-white/50 last:border-0 hover:bg-white/60 transition-colors duration-150 group">
                            <td className="px-4 py-4 font-semibold text-slate-900 flex items-center gap-2">
                              {row.year} 
                              {row.phase && (
                                <span className="bg-white/60 shadow-sm border border-white/80 text-slate-700 text-[10px] px-2 py-0.5 rounded-full uppercase tracking-wider">{row.phase}</span>
                              )}
                            </td>
                            <td className="px-4 py-4 font-bold text-slate-900 text-right group-hover:text-blue-600 transition-colors">
                              ₹{row.total.toFixed(1)} Cr
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  
                  
                </div>
              </div>
            </div>
          </section>


        </main>

        <Footer />
      </div>
    </div>
  );
}