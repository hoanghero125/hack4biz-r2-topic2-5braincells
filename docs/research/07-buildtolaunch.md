# 07. Working on BuildToLaunch

Sources: the organisers' guide, `assignment/Hướng-dẫn-sử-dụng-Buildtolaunch-Hack4Biz-Vòng-2.pdf` (5 pages, in Vietnamese; kept out of git, see [`assignment/README.md`](../../assignment/README.md)), read on 9 December 2026, and a first look at the team's Space on 10 December 2026.

BuildToLaunch is the platform where Hack4Biz expects each team to plan, work, track progress and ask for help during Round 2. Hack4Biz advisors can read the team's Space. The Vietnamese labels are given below because that is what the screens show.

## What the organisers expect from every team

The guide closes with four things for the whole team in Round 2:

1. Post an update at least twice a week (tab **Cập nhật**).
2. Keep the task board current (tab **Việc**).
3. Write a retro every week: what got done and what was hard.
4. Use **Nhờ Hack4Biz giúp** as soon as help is needed.

## The team's Space

Address: <https://buildtolaunch.org/p/5-braincells> (sign-in required).

| Part | Vietnamese label | What it is for |
|---|---|---|
| Tasks | Việc | The team's task list, with an assignee and a due date per task. Three views: list (Danh sách), board (Bảng) and timeline (Dòng thời gian) |
| Updates | Cập nhật | Short progress posts for the team and the organisers |
| Whiteboard | Bảng vẽ | A shared canvas |
| Members | Thành viên | Who is in the Space and with which role |
| Settings | Cài đặt | General settings, Beamy and the GitHub connection |
| Weekly goal | Mục tiêu | One goal for the week |
| Weekly retro | Retro hằng tuần | Three columns at the bottom of the tasks tab: less of (Bớt lại), more of (Làm nhiều hơn), keep (Giữ nguyên) |
| Dumper | Dumper | A store for notes and files. The organisers place their guides here |
| Help | Đang gặp vướng mắc? | The button **Nhờ Hack4Biz giúp**, described below |

**Roles:** owner (Chủ), manager (Quản lý), member (Thành viên) and advisor (Cố vấn). A manager can do nearly everything the owner can: add and edit tasks, invite people and change settings. Only the owner can transfer or archive the Space. An invite link adds people as members or advisors only.

**Beamy** is the platform's AI teammate. It suggests tasks, and a suggestion enters the board only when someone accepts it.

## How tasks tie to GitHub

The Space can be connected to one repository under Settings → GitHub (**Kết nối GitHub**). A private repository works, and only members of the Space see its activity.

- Each task has its own branch name. The guide says to use exactly that name on GitHub.
- Opening a pull request on that branch moves the task to in progress (**Đang làm**).
- Merging the pull request moves the task to done (**Hoàn thành**). The settings page adds that merged pull requests are recorded as finished tasks, and that this can be turned off under the general settings.
- A plain push does not move a task. It only appears in the repository activity.

**State on 10 December 2026:** the Space was not yet connected to a repository.

## What this means for our git workflow

- A task that is on the board uses the branch name the board gives it, so the board follows the pull request by itself. Work with no board entry uses `feature/<short-slug>`. This is decision D-11 in [06-decisions.md](06-decisions.md).
- The project setup work uses `feature/project-setup`, a name chosen before any board task existed for it, so the board does not follow it and its task has to be ticked by hand.
- We use GitFlow, where task pull requests target `develop` and not `main`. Whether the board reacts to pull requests into `develop` has not been checked. The first tracked pull request will show it.

## Sessions and dates

The Hack4Biz page on the platform (left sidebar, **Tổ chức của tôi** → Hack4Biz) has a Round 2 card that shows the next activity and the next milestone. Click **Mở** on that card to see every session and deadline. For a session, click **Tôi tham gia** beforehand to confirm, and **Điểm danh** when it starts to check in.

The guide's screenshots of that page show the entries below. They are taken from the guide, not from the live page, so check each one there.

| Entry | When | Note in the screenshot |
|---|---|---|
| Round 2 Training Workshop #1 | Tuesday 8 December 2026, 19:00 GMT+7 | Round 2 kicks off. Time to be confirmed |
| Round 2 Training Workshop #2 | Monday 14 December 2026, 19:00 GMT+7 | Midpoint workshop. Time to be confirmed |
| Round 2 ends: MVP and documents due | Wednesday 23 December 2026, 23:59 GMT+7 | Exact deadline and submission format to be confirmed by the Organizing Committee |

The case itself gives the deadline as 23:59 on 23 December 2026 without a time zone.

## Asking for help

- In the Space: **Nhờ Hack4Biz giúp**. Choose a blocker (**Một vướng mắc**, something is stopping the team) or a request (**Một yêu cầu**, the team needs something), write one or two sentences and click **Đánh dấu**.
- On the Hack4Biz page: **Nhờ trợ giúp**, then **Gửi câu hỏi**.
- The guide's advice is to ask early and not wait until everything is stuck.

## Not yet known

- The format of the branch names the board gives to tasks.
- Whether the help button is the official Q&A channel the case refers to, and where the organisers publish the clarifications log that outranks the case.
- The live Round 2 dates, which may differ from the sample screenshots.
