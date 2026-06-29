import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Header from './components/layout/Header';
import Sidebar from './components/layout/Sidebar';
import Dashboard from './pages/Dashboard';

export default function App() {
  return (
    <BrowserRouter>
      <div className="h-screen w-screen flex flex-col bg-[#0F172A] text-[#F8FAFC] overflow-hidden font-sans select-none">
        
        {/* Fixed Header (64px) */}
        <Header />

        {/* Row Container: Left Sidebar (280px), Right Main Page content space */}
        <div className="flex-1 flex min-h-0 overflow-hidden">
          {/* Left Sidebar */}
          <Sidebar />

          {/* Main workspace area */}
          <main className="flex-1 flex flex-col min-h-0 overflow-hidden">
            <Routes>
              <Route path="/" element={<Dashboard />} />
            </Routes>
          </main>
        </div>

      </div>
    </BrowserRouter>
  );
}
