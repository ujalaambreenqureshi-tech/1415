<?php
require_once __DIR__ . '/auth.php';

if (!admin_exists_php()) {
    header('Location: /admin/setup.php');
    exit;
}

$error = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $email = strtolower(trim($_POST['email'] ?? ''));
    $recovery = trim($_POST['recovery_phrase'] ?? '');
    $new_pass = $_POST['new_password'] ?? '';
    $confirm = $_POST['confirm_password'] ?? '';
    $record = get_admin_record();

    if (!$record || strtolower($record['email']) !== $email || !password_verify($recovery, $record['recovery_hash'])) {
        $error = 'Invalid email or recovery passphrase.';
    } elseif (strlen($new_pass) < 8) {
        $error = 'New password must be at least 8 characters long.';
    } elseif ($new_pass !== $confirm) {
        $error = 'Passwords do not match.';
    } else {
        $record['password_hash'] = password_hash($new_pass, PASSWORD_DEFAULT);
        $record['failed_attempts'] = 0;
        $record['locked_until'] = 0;
        $record['updated_at'] = date('c');
        save_admin_record($record);
        header('Location: /admin/login.php?reset=1');
        exit;
    }
}
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <title>Reset Owner Password | Jumma Couture by Noman</title>
  <link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&family=Montserrat:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font-family: 'Montserrat', sans-serif; background: #0E0D0D; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px; }
    .auth-card { background: #FAF8F5; border: 1px solid #CBB279; border-radius: 10px; max-width: 440px; width: 100%; padding: 34px 30px; box-shadow: 0 20px 50px rgba(0,0,0,0.45); }
    .brand-title { font-family: 'Cinzel', serif; font-size: 21px; color: #0E0D0D; margin: 0 0 6px 0; text-align: center; }
    .brand-sub { font-size: 11.5px; color: #8C7338; text-transform: uppercase; letter-spacing: 1.5px; font-weight: 700; text-align: center; margin-bottom: 22px; }
    .alert-error { background: #FEE2E2; border: 1px solid #FCA5A5; color: #991B1B; padding: 10px 14px; border-radius: 6px; font-size: 12.5px; margin-bottom: 16px; }
    .form-group { margin-bottom: 15px; }
    .form-group label { display: block; font-size: 12px; font-weight: 600; color: #2A2621; margin-bottom: 6px; }
    .form-control { width: 100%; padding: 11px 14px; border: 1.5px solid #DDD6CA; border-radius: 6px; font-size: 13.5px; background: #FFF; }
    .btn-submit { width: 100%; padding: 13px; background: #0E0D0D; color: #FAF8F5; border: none; border-radius: 6px; font-size: 13px; font-weight: 700; letter-spacing: 1px; cursor: pointer; text-transform: uppercase; }
    .btn-submit:hover { background: #BFA15F; color: #0E0D0D; }
    .back-link { display: block; text-align: center; margin-top: 16px; font-size: 12px; color: #6E6860; text-decoration: none; }
  </style>
</head>
<body>
  <div class="auth-card">
    <h1 class="brand-title">Reset Owner Password</h1>
    <div class="brand-sub">Jumma Couture by Noman</div>
    <?php if ($error): ?><div class="alert-error"><?= htmlspecialchars($error) ?></div><?php endif; ?>
    <form method="POST" autocomplete="off">
      <div class="form-group"><label>Registered Owner Email</label><input type="email" name="email" class="form-control" required /></div>
      <div class="form-group"><label>Personal Recovery Passphrase</label><input type="password" name="recovery_phrase" class="form-control" required /></div>
      <div class="form-group"><label>New Password (min 8 chars)</label><input type="password" name="new_password" class="form-control" required minlength="8" /></div>
      <div class="form-group"><label>Confirm New Password</label><input type="password" name="confirm_password" class="form-control" required minlength="8" /></div>
      <button type="submit" class="btn-submit">Verify &amp; Reset Password</button>
    </form>
    <a href="/admin/login.php" class="back-link">← Back to Owner Login</a>
  </div>
</body>
</html>

