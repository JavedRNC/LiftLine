import { RoleTabs } from '@/components/tabs';
import { useI18n } from '@/lib/i18n';

export default function StaffLayout() {
  const { t } = useI18n();
  return (
    <RoleTabs
      roles={['owner', 'manager', 'front_desk']}
      tabs={[
        { name: 'dashboard', title: t('dashboard'), icon: 'stats-chart' },
        { name: 'members', title: t('members'), icon: 'people' },
        { name: 'checkin', title: t('checkIn'), icon: 'qr-code' },
        { name: 'reminders', title: t('reminders'), icon: 'logo-whatsapp' },
        { name: 'more', title: t('more'), icon: 'menu' },
      ]}
    />
  );
}
