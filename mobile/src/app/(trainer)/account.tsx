import { AccountCard, ProfileHero } from '@/components/account';
import { Screen } from '@/components/ui';

export default function TrainerAccount() {
  return (
    <Screen hero={<ProfileHero />}>
      <AccountCard />
    </Screen>
  );
}
