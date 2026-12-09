<?php
require_once __DIR__ . '/auth.php';

if (admin_exists_php()) {
    header('Location: /admin/login.php');
    exit;
}

$error = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $email = strtolower(trim($_POST['email'] ?? ''));
    $password = $_POST['password'] ?? '';
    $confirm = $_POST['confirm_password'] ?? '';
    $recovery = trim($_POST['recovery_phrase'] ?? '');

    if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        $error = 'Please enter a valid email address.';
    } elseif (strlen($password) < 8) {
        $error = 'Password must be at least 8 characters long.';
    } elseif ($password !== $confirm) {
        $error = 'Passwords do not match.';
    } elseif (strlen($recovery) < 6) {
        $error = 'Recovery passphrase must be at least 6 characters long.';
    } else {
        $record = [
            'email' => $email,
            'password_hash' => password_hash($password, PASSWORD_DEFAULT),
            'recovery_hash' => password_hash($recovery, PASSWORD_DEFAULT),
            'failed_attempts' => 0,
            'locked_until' => 0,
            'created_at' => date('c')
        ];
        if (save_admin_record($record)) {
            $_SESSION['jc_admin_logged_in'] = true;
            $_SESSION['jc_admin_email'] = $email;
            header('Location: /admin/orders.php');
            exit;
        } else {
            $error = 'Unable to save owner credentials. Check folder permissions.';
        }
    }
}
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <title>Owner Initial Setup | Jumma Couture by Noman</title>
  <link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&family=Montserrat:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font-family: 'Montserrat', sans-serif; background: #0E0D0D; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px; }
    .auth-card { background: #FAF8F5; border: 1px solid #CBB279; border-radius: 10px; max-width: 460px; width: 100%; padding: 34px 30px; box-shadow: 0 20px 50px rgba(0,0,0,0.45); }
    .brand-title { font-family: 'Cinzel', serif; font-size: 22px; color: #0E0D0D; margin: 0 0 6px 0; text-align: center; }
    .brand-sub { font-size: 11.5px; color: #8C7338; text-transform: uppercase; letter-spacing: 1.5px; font-weight: 700; text-align: center; margin-bottom: 20px; }
    .info-box { background: #FFF9EB; border: 1px solid #E5D4A6; border-radius: 6px; padding: 12px 14px; font-size: 12px; color: #5C491E; line-height: 1.5; margin-bottom: 18px; }
    .alert-error { background: #FEE2E2; border: 1px solid #FCA5A5; color: #991B1B; padding: 10px 14px; border-radius: 6px; font-size: 12.5px; margin-bottom: 16px; }
    .form-group { margin-bottom: 15px; }
    .form-group label { display: block; font-size: 12px; font-weight: 600; color: #2A2621; margin-bottom: 6px; }
    .form-control { width: 100%; padding: 11px 14px; border: 1.5px solid #DDD6CA; border-radius: 6px; font-size: 13.5px; background: #FFF; }
    .btn-submit { width: 100%; padding: 13px; background: #0E0D0D; color: #FAF8F5; border: none; border-radius: 6px; font-size: 13px; font-weight: 700; letter-spacing: 1px; cursor: pointer; text-transform: uppercase; }
    .btn-submit:hover { background: #BFA15F; color: #0E0D0D; }
  </style>
</head>
<body>
  <div class="auth-card">
    <h1 class="brand-title">Owner Account Setup</h1>
    <div class="brand-sub">Jumma Couture by Noman</div>
    <div class="info-box"><strong>One-Time Setup:</strong> No default password exists. Enter your own email, password, and personal recovery passphrase to secure your dashboard.</div>
    <?php if ($error): ?><div class="alert-error"><?= htmlspecialchars($error) ?></div><?php endif; ?>
    <form method="POST" autocomplete="off">
      <div class="form-group"><label>Owner Email</label><input type="email" name="email" class="form-control" required placeholder="Enter your private admin email" /></div>
      <div class="form-group"><label>Create Password (min 8 chars)</label><input type="password" name="password" class="form-control" required minlength="8" /></div>
      <div class="form-group"><label>Confirm Password</label><input type="password" name="confirm_password" class="form-control" required minlength="8" /></div>
      <div class="form-group"><label>Recovery Passphrase (min 6 chars)</label><input type="password" name="recovery_phrase" class="form-control" required minlength="6" /></div>
      <button type="submit" class="btn-submit">Create Owner Account &amp; Lock Portal</button>
    </form>
  </div>
</body>
</html>

