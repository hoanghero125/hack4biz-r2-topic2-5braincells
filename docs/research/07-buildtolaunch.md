Working notes of the team, not part of the submission.

# 07. Working on BuildToLaunch

Sources: the organisers' guide, `assignment/Hướng-dẫn-sử-dụng-Buildtolaunch-Hack4Biz-Vòng-2.pdf` (5 pages, in Vietnamese; kept out of git, see [`assignment/README.md`](../../assignment/README.md)), read on 9 December 2026; the organisers' mentor guide in the Space's Dumper (`Huong-dan-mentor.pdf`, 8 pages); a read-only look at the team's Space and the Hack4Biz pages on 10 December 2026, and the platform's own help text read on 14 December 2026, after the Space was connected to the repository.

BuildToLaunch is the platform where Hack4Biz expects each team to plan, work, track progress and ask for help during Round 2. Hack4Biz advisors can read the team's Space. The Vietnamese labels are given below because that is what the screens show.

## What the organisers expect from every team

The guide closes with four things for the whole team in Round 2:

1. Post an update at least twice a week (tab **Cập nhật**).
2. Keep the task board current (tab **Việc**).
3. Write a retro every week: what got done and what was hard.
4. Use **Nhờ Hack4Biz giúp** as soon as help is needed.

## The team's Space

The team's Space needs a sign-in.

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

**State on 10 December 2026:** the Space was not yet connected to a repository. Tasks carry ids of the form `BRAI-5`. A task showed no branch name while the Space was unconnected.

### What the platform's help text says

Read on 14 December 2026, after the Space was connected to the repository.

- Pushes and pull requests appear in the repository activity.
- Each task can have a branch name. It is set with a suggest button (**Gợi ý**) and saved with the task. The branch on GitHub must match it exactly.
- An open pull request moves the task to **Đang làm** with the label "PR đang mở".
- A merged pull request moves the task to **Hoàn thành** with the label "Đã merge". It never moves back.
- A plain push moves nothing.
- When the names do not match, nothing syncs and no error is shown.

### What was observed

- A merged pull request whose branch matches no task is recorded as a new finished task titled "PR #n: <pull request title>". That is how English titles appeared on the board.
- The suggest button was not found in the task form on 14 December, so the branch name of a task could not be read. The branch name format is still unknown.

## The board and a task's fields

Read from the platform on 10 December 2026.

- **Three views of the tasks:** list (**Danh sách**), board (**Bảng**) and timeline (**Dòng thời gian**).
- **Four board columns:** not started (**Chưa bắt đầu**), in progress (**Đang làm**), waiting for review (**Chờ duyệt**) and done (**Hoàn thành**).
- **Creating a task:** the button **Việc mới** opens a single box for the title and an add button (**Thêm**). Everything else is set by opening the task.
- **Fields of a task:** description (**Mô tả**), assignees (**Người phụ trách**, one tick box per member labelled **Giao cho** and the member's name, so a task can have more than one), start date (**Ngày bắt đầu**), due date (**Hạn**), label (**Nhãn**), sub-tasks (**Việc nhỏ**), linked notes and files with a button to attach from the Dumper (**Gắn từ Dumper**), and a tick box that counts the task toward the week's goal (**Tính vào mục tiêu tuần này**). That box is disabled until the week has a goal.
- **Editing a task:** clicking a task opens a form (**Sửa việc**) with a save button (**Lưu việc**). A label is saved only after Enter is pressed in the label box, which turns the text into a tag; some words are mapped to a preset label (typing `api` gave `backend`). A sub-task is added by typing it and pressing Enter, and the list then shows the task's progress, for example 0/1.
- **Changing the status:** on the board view each card has a button that moves it to the next column, for example **Chuyển sang Đang làm**. The task form has no status field. A task's row menu in the list (**Menu việc**) offers a weekly focus, a priority and delete.
- **Task ids:** each task gets an id of the form `BRAI-7`, shown on its card.
- **Importing tasks:** the button **Nhập việc** takes a pasted list, a file (CSV, TSV, Trello JSON or the first sheet of an Excel file), a Google Sheet or a Notion database. Its column step offers only three targets: title (**Tiêu đề**), notes (**Ghi chú**) and status (**Trạng thái**). Assignees, dates and labels cannot be imported. A pasted comma-separated line was read as one column. No import was carried out.
- **Suggested tasks:** the assistant Beamy proposes generic starter tasks (four were waiting on 10 December). On the board each one can be accepted (**Chấp nhận**), edited (**Sửa**) or declined (**Từ chối**), and one button accepts them all (**Chấp nhận cả 4**). The list view offers the same with **Thêm cả 4**.
- **The week's goal:** set with the button **Đặt mục tiêu** in the goal panel (**Mục tiêu**) of the tasks tab.
- **Space settings (Cài đặt):** three parts, general (**Chung**), **Beamy** and **GitHub**. The general part holds the name, the address, a one-line introduction (**Một câu giới thiệu**), a longer description (**Mô tả**) and a save button (**Lưu thay đổi**). The introduction and the description were empty on 10 December.
- **The week's main tasks:** the platform's start-up checklist says up to three tasks can be pinned to the top of the list for the week.
- **Member areas:** on the members tab, each member's area is changed with the button **Sửa mảng phụ trách**, or set for the first time with **+ Chọn mảng phụ trách**.
- **Help:** the button **Nhờ Hack4Biz giúp** sits in a panel named **Đang gặp vướng mắc?** on the tasks tab, next to a second button for asking the community (**Hỏi cộng đồng**).

**State on 10 December 2026, later the same day:** the board was empty and no weekly goal was set.

## What this means for our git workflow

- A task that is on the board uses the branch name the board gives it, so the board follows the pull request by itself. Work with no board entry uses `feature/<short-slug>`. This is decision D-11 in [06-decisions.md](06-decisions.md).
- The project setup work uses `feature/project-setup`, a name chosen before any board task existed for it, so the board does not follow it and its task has to be ticked by hand.
- We use GitFlow, where task pull requests target `develop` and not `main`. Merged pull requests into `develop` do appear on the board, as separate items when the branch name matches no task. The automatic move of a task by its own branch will be checked with the first pull request made on a task's branch.

## Sessions and dates

The Hack4Biz page on the platform (left sidebar, **Tổ chức của tôi** → Hack4Biz) has a Round 2 card that shows the next activity and the next milestone. Click **Mở** on that card to see every session and deadline. For a session, click **Tôi tham gia** beforehand to confirm, and **Điểm danh** when it starts to check in.

The entries below were confirmed on the live Round 2 programme page on 10 December 2026. That page also has a showcase of submissions per milestone, which was empty.

| Entry | When | Note in the screenshot |
|---|---|---|
| Round 2 Training Workshop #1 | Tuesday 8 December 2026, 19:00 GMT+7 | Round 2 kicks off. Already past |
| Round 2 Training Workshop #2 | Monday 14 December 2026, 19:00 GMT+7 | Midpoint workshop. Time to be confirmed |
| Round 2 ends: MVP and documents due | Wednesday 23 December 2026, 23:59 GMT+7 | Exact deadline and submission format to be confirmed by the Organizing Committee |

The case itself gives the deadline as 23:59 on 23 December 2026 without a time zone.

## Asking for help

- In the Space: **Nhờ Hack4Biz giúp**. Choose a blocker (**Một vướng mắc**, something is stopping the team) or a request (**Một yêu cầu**, the team needs something), write one or two sentences and click **Đánh dấu**.
- On the Hack4Biz page: **Nhờ trợ giúp**, then **Gửi câu hỏi**.
- The guide's advice is to ask early and not wait until everything is stuck.
- **A reply sends no notification.** The mentor guide says the person who asked sees an answer only when they open the page again, so someone has to check back.

## Mentors and advisors

From the organisers' mentor guide:

- An **advisor** (Cố vấn) is given a seat in a Space by the organisation. Advisors can read the whole Space and comment, but cannot change its tasks. Our Space has Hack4Biz advisors, so everything posted there is visible to the organisers.
- A **mentor** (Người hướng dẫn) is paired with people, answers their help questions, logs meetings and gives feedback on programme submissions. Mentor feedback carries no score. No mentor was paired with the team on 10 December 2026.
- The organisation can switch on a weekly pulse, where each participant marks the week as shipped, working or stuck.

## Not yet known

- The format of the branch names the board gives to tasks. The Space is connected, but the suggest button was not found in the task form on 14 December.
- Whether the help button is the official Q&A channel the case refers to, and where the organisers publish the clarifications log that outranks the case.
- The exact deadline and the submission format. The live page still says they are to be confirmed by the Organizing Committee.
