import { RoleTabs } from '@/components/tabs';
import { useI18n } from '@/lib/i18n';

export default function MemberLayout() {
  const { t } = useI18n();
  return (
    <RoleTabs
      roles={['member']}
      tabs={[
        { name: 'home', title: t('home'), icon: 'home' },
        { name: 'book', title: t('classes'), icon: 'calendar' },
        { name: 'programs', title: t('plans'), icon: 'barbell' },
        { name: 'progress', title: t('progress'), icon: 'trending-up' },
        { name: 'me', title: t('profile'), icon: 'person' },
      ]}
    />
  );
}
