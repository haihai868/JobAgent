import React from 'react';
import { useApp } from '../../context/AppContext';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { ToastContainer } from '../ui/Toast';
import { DashboardHome } from '../dashboard/DashboardHome';
import { CVList } from '../cv/CVList';
import { ProfileEditor } from '../profile/ProfileEditor';
import { JobsView } from '../jobs/JobsView';
import { SavedJobsList } from '../saved/SavedJobsList';
import { AIAssistantDrawer } from '../assistant/AIAssistantDrawer';
import { AuthModal } from '../auth/AuthModal';

export const Layout: React.FC = () => {
  const { activeTab } = useApp();

  const renderContent = () => {
    switch (activeTab) {
      case 'dashboard':
        return <DashboardHome />;
      case 'cvs':
        return <CVList />;
      case 'profile':
        return <ProfileEditor />;
      case 'jobs':
        return <JobsView />;
      case 'saved_jobs':
        return <SavedJobsList />;
      case 'assistant':
        return <JobsView />;
      default:
        return <DashboardHome />;
    }
  };

  return (
    <div className="app-container">
      <Sidebar />
      <div className="main-content">
        <Header />
        <main className="content-body">
          {renderContent()}
        </main>
        <AIAssistantDrawer />
        <ToastContainer />
        <AuthModal />
      </div>
    </div>
  );
};
