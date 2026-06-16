import React from 'react';
import { BrowserRouter as Router, Routes, Route, NavLink } from 'react-router-dom';
import Dashboard from './pages/Dashboard';
import Simulation from './pages/Simulation';
import Decisions from './pages/Decisions';
import Forecast from './pages/Forecast';
import './App.css';

export default function App() {
  return (
    <Router>
      <div style={{ fontFamily: "'Google Sans', Roboto, system-ui, sans-serif", background: '#202124', minHeight: '100vh', color: '#e8eaed' }}>
        {/* Top bar */}
        <div style={{ background: '#292a2d', borderBottom: '1px solid #3c4043', height: '48px', display: 'flex', alignItems: 'center', padding: '0 16px', gap: '12px', position: 'sticky', top: 0, zIndex: 100 }}>
          {/* Google logo */}
          <div style={{ display: 'flex', gap: '2px', marginRight: '4px' }}>
            {[['#4285f4','G'],['#ea4335','o'],['#fbbc04','o'],['#4285f4','g'],['#34a853','l'],['#ea4335','e']].map(([c,l],i) => (
              <span key={i} style={{ color: c, fontSize: '18px', fontWeight: '500', lineHeight: 1 }}>{l}</span>
            ))}
          </div>
          <div style={{ width: '1px', height: '20px', background: '#5f6368', margin: '0 8px' }} />
          <span style={{ fontSize: '14px', color: '#e8eaed', fontWeight: '400' }}>Cloud Monitoring</span>
          <span style={{ fontSize: '12px', color: '#8ab4f8', background: '#1a3a5c', padding: '2px 8px', borderRadius: '4px', fontWeight: '500' }}>ScalingEngine</span>

          {/* Nav */}
          <div style={{ display: 'flex', marginLeft: '16px', height: '48px' }}>
            {[
              { to: '/', label: 'Dashboard' },
              { to: '/simulation', label: 'Simulation' },
              { to: '/decisions', label: 'Decisions' },
              { to: '/forecast', label: 'Forecast' },
            ].map(({ to, label }) => (
              <NavLink key={to} to={to} end style={({ isActive }) => ({
                color: isActive ? '#8ab4f8' : '#9aa0a6',
                textDecoration: 'none', fontSize: '13px', fontWeight: '500',
                padding: '0 16px', height: '48px', display: 'flex', alignItems: 'center',
                borderBottom: isActive ? '3px solid #8ab4f8' : '3px solid transparent',
              })}>{label}</NavLink>
            ))}
          </div>

          {/* Right side */}
          <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <div style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#34a853', boxShadow: '0 0 4px #34a853' }} />
              <span style={{ fontSize: '12px', color: '#9aa0a6' }}>All systems operational</span>
            </div>
            <div style={{ width: '28px', height: '28px', borderRadius: '50%', background: '#1a73e8', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '12px', fontWeight: '500', color: '#fff' }}>M</div>
          </div>
        </div>

        {/* Left sidebar */}
        <div style={{ display: 'flex', minHeight: 'calc(100vh - 48px)' }}>
          <div style={{ width: '200px', background: '#292a2d', borderRight: '1px solid #3c4043', padding: '8px 0', flexShrink: 0 }}>
            <div style={{ padding: '8px 16px 4px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: '500' }}>
              Autoscaler
            </div>
            {[
              { to: '/', label: 'Overview', icon: '⊞' },
              { to: '/simulation', label: 'Simulation', icon: '▷' },
              { to: '/decisions', label: 'Decisions', icon: '≡' },
              { to: '/forecast', label: 'Forecast', icon: '↗' },
            ].map(({ to, label, icon }) => (
              <NavLink key={to} to={to} end style={({ isActive }) => ({
                display: 'flex', alignItems: 'center', gap: '10px',
                padding: '8px 16px', textDecoration: 'none',
                color: isActive ? '#8ab4f8' : '#9aa0a6',
                background: isActive ? '#1a3a5c22' : 'transparent',
                borderRight: isActive ? '3px solid #8ab4f8' : '3px solid transparent',
                fontSize: '13px', fontWeight: isActive ? '500' : '400',
              })}>
                <span style={{ fontSize: '14px' }}>{icon}</span>
                {label}
              </NavLink>
            ))}

            <div style={{ margin: '16px 0 4px', padding: '8px 16px 4px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: '500', borderTop: '1px solid #3c4043' }}>
              Services
            </div>
            {['payment-service', 'auth-service', 'order-service'].map(svc => (
              <div key={svc} style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '6px 16px', fontSize: '12px', color: '#9aa0a6' }}>
                <div style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#34a853', flexShrink: 0 }} />
                {svc.replace('-service', '')}
              </div>
            ))}
          </div>

          {/* Main content */}
          <div style={{ flex: 1, overflow: 'auto' }}>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/simulation" element={<Simulation />} />
              <Route path="/decisions" element={<Decisions />} />
              <Route path="/forecast" element={<Forecast />} />
            </Routes>
          </div>
        </div>
      </div>
    </Router>
  );
}